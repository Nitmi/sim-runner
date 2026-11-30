#![no_main]
#![no_std]

use core::arch::{asm, global_asm};
use core::panic::PanicInfo;
use core::ptr::{read_volatile, write_volatile};

global_asm!(
    r#"
    .syntax unified
    .cpu cortex-m4
    .thumb
    .section .vector_table,"a",%progbits
    .align 2
    .word 0x20040000
    .word Reset
    .rept 14
    .word DefaultHandler
    .endr
    .word POWER_CLOCK
    .rept 47
    .word DefaultHandler
    .endr
    .section .text.Reset,"ax",%progbits
    .global Reset
    .type Reset,%function
    .thumb_func
Reset:
    cpsid i
    bl rust_main
    b .
    .thumb_func
DefaultHandler:
    b .
"#
);

const UART: usize = 0x4000_2000;
const CLOCK: usize = 0x4000_0000;
const MAILBOX: usize = 0x2000_1000;

fn write(base: usize, offset: usize, value: u32) {
    unsafe { write_volatile((base + offset) as *mut u32, value) };
}

fn read(base: usize, offset: usize) -> u32 {
    unsafe { read_volatile((base + offset) as *const u32) }
}

fn send(bytes: &[u8]) {
    for &byte in bytes {
        write(UART, 0x11c, 0);
        write(UART, 0x51c, u32::from(byte));
        while read(UART, 0x11c) == 0 {
            core::hint::spin_loop();
        }
    }
}

fn hex(value: u32) {
    let mut field = [0; 8];
    for (index, digit) in field.iter_mut().enumerate() {
        *digit = b"0123456789ABCDEF"[((value >> ((7 - index) * 4)) & 15) as usize];
    }
    send(&field);
}

#[unsafe(no_mangle)]
pub extern "C" fn POWER_CLOCK() {
    let mask = read(CLOCK, 0x304);
    let vector = read(0xe000_ed00, 4) & 0x1ff;
    // Both events share an IRQ. Service only flags with their own mask bit set.
    for (channel, tag) in [(0, b"H"), (1, b"L")] {
        let offset = 0x100 + 4 * channel;
        let before = read(CLOCK, offset);
        if before == 0 || mask & (1 << channel) == 0 {
            continue;
        }
        write(CLOCK, offset, 0);
        let after = read(CLOCK, offset);
        send(b"SIM_NRF_CLOCK_SAMPLE ");
        send(tag);
        for (prefix, value) in [
            (b" E=", before),
            (b" A=", after),
            (b" M=", mask),
            (b" V=", vector),
        ] {
            send(prefix);
            hex(value);
        }
        send(b"\r\n");
    }
}

fn wait_for(stage: u32) {
    while read(MAILBOX, 0) < stage {
        core::hint::spin_loop();
    }
}

#[unsafe(no_mangle)]
pub extern "C" fn rust_main() -> ! {
    write(UART, 0x524, 0x01d7_e000);
    write(UART, 0x500, 4);
    write(UART, 0x008, 1);
    write(CLOCK, 0x518, 1);
    write(CLOCK, 0x304, 3);
    if !cfg!(sim_irq_disabled) {
        write(0xe000_e100, 0, 1);
    }
    send(b"SIM_NRF_CLOCK_READY v1\r\n");
    send(concat!("SIM_NRF_CLOCK_BUILD ", env!("SIM_BUILD_ID"), "\r\n").as_bytes());

    wait_for(1);
    write(CLOCK, 0x000, 1);
    write(CLOCK, 0x008, 1);
    wait_for(2);
    unsafe { asm!("cpsie i", "isb", options(nostack, preserves_flags)) };
    wait_for(3);

    write(CLOCK, 0x004, 1);
    write(CLOCK, 0x00c, 1);
    send(b"SIM_NRF_CLOCK_STOPPED\r\n");
    idle()
}

fn idle() -> ! {
    loop {
        unsafe { asm!("wfi", options(nomem, nostack, preserves_flags)) };
    }
}

#[panic_handler]
fn panic(_: &PanicInfo<'_>) -> ! {
    idle()
}
