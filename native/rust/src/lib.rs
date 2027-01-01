#![forbid(unsafe_op_in_unsafe_fn)]
//! Safe Rust bindings over the NOVA C ABI.
//!
//! Ownership contract:
//! - All ABI values are plain integers copied by value; no heap ownership crosses
//!   the FFI boundary.
//! - [`OutSlot<T>`] models caller-owned output storage: the caller owns the
//!   slot, passes exclusive access to the ABI call, then reads the initialized
//!   value. It implements Drop (explicit ownership boundary) and does not leak.
//! - No returned pointer/handle ownership is transferred by these bindings.
//!
//! Error contract:
//! - FFI calls are panic-forbidden; every fallible operation returns
//!   `Result<T, NovaError>`.
//! - Status codes from the C ABI are mapped exhaustively.

use core::ffi::c_uint;
use core::fmt;

#[repr(u32)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum NovaError {
    InvalidArgument = 1,
    Overflow = 2,
    DivideByZero = 3,
    Underflow = 4,
    Unknown = 255,
}

impl NovaError {
    pub fn from_status(status: u32) -> Self {
        match status {
            1 => Self::InvalidArgument,
            2 => Self::Overflow,
            3 => Self::DivideByZero,
            4 => Self::Underflow,
            _ => Self::Unknown,
        }
    }

    pub fn status_code(self) -> u32 {
        self as u32
    }
}

impl fmt::Display for NovaError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let name = match self {
            Self::InvalidArgument => "invalid_argument",
            Self::Overflow => "overflow",
            Self::DivideByZero => "divide_by_zero",
            Self::Underflow => "underflow",
            Self::Unknown => "unknown",
        };
        write!(f, "{name} ({})", self.status_code())
    }
}

impl std::error::Error for NovaError {}

/// Caller-owned output slot. The caller keeps ownership of the memory; the FFI
/// only borrows it mutably for the duration of the call.
#[derive(Debug)]
pub struct OutSlot<T: Copy + Default> {
    value: T,
}

impl<T: Copy + Default> OutSlot<T> {
    pub fn new() -> Self {
        Self { value: T::default() }
    }

    pub fn as_mut_ptr(&mut self) -> *mut T {
        &mut self.value as *mut T
    }

    pub fn get(&self) -> T {
        self.value
    }
}

impl<T: Copy + Default> Default for OutSlot<T> {
    fn default() -> Self {
        Self::new()
    }
}

impl<T: Copy + Default> Drop for OutSlot<T> {
    fn drop(&mut self) {
        // Explicit ownership boundary: slot memory is released here (stack/inline).
    }
}

#[link(name = "nova_abi", kind = "static")]
extern "C" {
    fn nova_abi_version() -> u32;
    fn nova_i32_add_checked(left: i32, right: i32, out_value: *mut i32) -> c_uint;
    fn nova_i32_div_checked(left: i32, right: i32, out_value: *mut i32) -> c_uint;
    fn nova_u64_add_checked(left: u64, right: u64, out_value: *mut u64) -> c_uint;
    fn nova_u64_sub_checked(left: u64, right: u64, out_value: *mut u64) -> c_uint;
}

pub fn abi_version() -> u32 {
    unsafe { nova_abi_version() }
}

fn status_to_result<T: Copy + Default>(status: u32, slot: &OutSlot<T>) -> Result<T, NovaError> {
    if status == 0 {
        Ok(slot.get())
    } else {
        Err(NovaError::from_status(status))
    }
}

pub fn i32_add_checked(left: i32, right: i32) -> Result<i32, NovaError> {
    let mut out = OutSlot::<i32>::new();
    let status = unsafe { nova_i32_add_checked(left, right, out.as_mut_ptr()) } as u32;
    status_to_result(status, &out)
}

pub fn i32_div_checked(left: i32, right: i32) -> Result<i32, NovaError> {
    let mut out = OutSlot::<i32>::new();
    let status = unsafe { nova_i32_div_checked(left, right, out.as_mut_ptr()) } as u32;
    status_to_result(status, &out)
}

pub fn u64_add_checked(left: u64, right: u64) -> Result<u64, NovaError> {
    let mut out = OutSlot::<u64>::new();
    let status = unsafe { nova_u64_add_checked(left, right, out.as_mut_ptr()) } as u32;
    status_to_result(status, &out)
}

pub fn u64_sub_checked(left: u64, right: u64) -> Result<u64, NovaError> {
    let mut out = OutSlot::<u64>::new();
    let status = unsafe { nova_u64_sub_checked(left, right, out.as_mut_ptr()) } as u32;
    status_to_result(status, &out)
}

/// Exposes the raw status for a null output pointer case (caller owns nothing
/// because no valid output was provided; ABI must reject).
pub fn i32_add_null_out_status(left: i32, right: i32) -> u32 {
    unsafe { nova_i32_add_checked(left, right, core::ptr::null_mut()) as u32 }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn version_is_exposed() {
        assert_eq!(abi_version(), (0 << 16) | 1);
    }

    #[test]
    fn checked_add_ok() {
        assert_eq!(i32_add_checked(20, 22).unwrap(), 42);
        assert_eq!(u64_add_checked(u64::MAX - 1, 1).unwrap(), u64::MAX);
    }

    #[test]
    fn checked_errors_are_explicit() {
        assert_eq!(i32_add_checked(i32::MAX, 1).unwrap_err(), NovaError::Overflow);
        assert_eq!(i32_div_checked(1, 0).unwrap_err(), NovaError::DivideByZero);
        assert_eq!(i32_div_checked(i32::MIN, -1).unwrap_err(), NovaError::Overflow);
        assert_eq!(u64_sub_checked(0, 1).unwrap_err(), NovaError::Underflow);
    }

    #[test]
    fn null_output_pointer_is_rejected() {
        assert_eq!(i32_add_null_out_status(1, 2), NovaError::InvalidArgument.status_code());
    }

    #[test]
    fn out_slot_is_caller_owned_and_reusable() {
        let mut out = OutSlot::<i32>::new();
        assert_eq!(out.get(), 0);
        let status = unsafe { nova_i32_add_checked(2, 3, out.as_mut_ptr()) } as u32;
        assert_eq!(status, 0);
        assert_eq!(out.get(), 5);
        // explicit drop boundary (ownership)
        drop(out);
    }
}
