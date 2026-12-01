#![no_main]
#![no_std]

use core::{
    arch::{asm, global_asm},
    panic::PanicInfo,
    ptr::{read_volatile, write_volatile},
};

global_asm!(
    r#"
    .syntax unified
    .cpu cortex-m4
    .thumb
    .section .vector_table,"a",%progbits
    .word 0x20040000
    .word Reset
    .rept 43
    .word DefaultHandler
    .endr
    .word pdm_irq
    .rept 18
    .word DefaultHandler
    .endr
    .section .text.Reset,"ax",%progbits
    .global Reset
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
const PDM: usize = 0x4001_d000;
const BUFFER: usize = 0x2000_0104;

fn set(base: usize, offset: usize, value: u32) {
    unsafe { write_volatile((base + offset) as *mut u32, value) };
}

fn get(base: usize, offset: usize) -> u32 {
    unsafe { read_volatile((base + offset) as *const u32) }
}

fn send(bytes: &[u8]) {
    for &byte in bytes {
        set(UART, 0x11c, 0);
        set(UART, 0x51c, u32::from(byte));
        while get(UART, 0x11c) == 0 {
            core::hint::spin_loop();
        }
    }
}

fn hex(value: u32) {
    let mut field = *b" 00000000";
    for index in 0..8 {
        let digit = ((value >> (28 - 4 * index)) & 0xf) as u8;
        field[index + 1] = if digit < 10 {
            b'0' + digit
        } else {
            b'A' + digit - 10
        };
    }
    send(&field);
}

fn idle() -> ! {
    loop {
        unsafe { asm!("wfi", options(nomem, nostack, preserves_flags)) };
    }
}

#[unsafe(no_mangle)]
pub extern "C" fn rust_main() -> ! {
    set(UART, 0x524, 0x01d7_e000);
    set(UART, 0x500, 4);
    set(UART, 0x008, 1);
    send(
        concat!(
            "SIM_NRF_PDM_READY v1\r\nSIM_NRF_PDM_BUILD ",
            env!("SIM_BUILD_ID"),
            "\r\n"
        )
        .as_bytes(),
    );
    set(PDM, 0x500, 1);
    set(PDM, 0x304, 4);
    #[cfg(not(sim_irq_disabled))]
    set(0xe000_e100, 0, 1 << 29);
    unsafe { asm!("cpsie i", options(nomem, nostack, preserves_flags)) };
    set(PDM, 0x000, 1);
    idle()
}

#[unsafe(no_mangle)]
pub extern "C" fn pdm_irq() {
    set(PDM, 0x308, 4);
    let end = get(PDM, 0x108);
    set(PDM, 0x108, 0);
    let cleared = get(PDM, 0x108);
    let vector: u32;
    unsafe { asm!("mrs {}, IPSR", out(reg) vector, options(nomem, nostack, preserves_flags)) };
    let buffer = [
        get(BUFFER - 4, 0),
        get(BUFFER, 0),
        get(BUFFER, 4),
        get(BUFFER, 8),
        get(BUFFER, 12),
        get(BUFFER, 16),
    ];
    send(b"SIM_NRF_PDM_SAMPLE");
    for value in [vector, end, cleared] {
        hex(value);
    }
    for value in buffer {
        hex(value);
    }
    send(b"\r\n");
}

#[panic_handler]
fn panic(_: &PanicInfo<'_>) -> ! {
    idle()
}
