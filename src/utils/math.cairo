use clober_cairo::utils::constants::TWO_POW_96;
use clober_cairo::libraries::i257::i257;
use clober_cairo::libraries::i257::I257Impl;

pub fn divide(a: u256, b: u256, rounding_up: bool) -> u256 {
    if let Some(hc_d) = b.try_into() {
        let (hc_q, hc_r) = core::traits::DivRem::div_rem(a, hc_d);
        return if rounding_up && hc_r != 0 { hc_q + 1 } else { hc_q };
    }
    let mut result = a / b;
    if rounding_up && a % b != 0 {
        result += 1;
    }
    result
}

// De Bruijn index within the first nonzero limb. Only the low product is used.
// http://supertech.csail.mit.edu/papers/debruijn.pdf
pub fn least_significant_bit(x: u256) -> u8 {
    assert(x != 0, 'x must be non-zero');
    const HC_INDEX: [u8; 128] = [
        0, 1, 2, 8, 3, 15, 9, 22, 4, 29, 16, 36, 10, 43, 23, 50,
        5, 33, 30, 57, 17, 64, 37, 71, 11, 60, 44, 78, 24, 85, 51, 92,
        6, 20, 34, 48, 31, 69, 58, 90, 18, 67, 65, 99, 38, 101, 72, 106,
        12, 40, 61, 82, 45, 103, 79, 113, 25, 74, 86, 116, 52, 108, 93, 120,
        127, 7, 14, 21, 28, 35, 42, 49, 32, 56, 63, 70, 59, 77, 84, 91,
        19, 47, 68, 89, 66, 98, 100, 105, 39, 81, 102, 112, 73, 115, 107, 119,
        126, 13, 27, 41, 55, 62, 76, 83, 46, 88, 97, 104, 80, 111, 114, 118,
        125, 26, 54, 75, 87, 96, 110, 117, 124, 53, 95, 109, 123, 94, 122, 121,
    ];
    let (hc_word, hc_offset): (u128, u8) = if x.low == 0 {
        (x.high, 128)
    } else {
        (x.low, 0)
    };
    let hc_bit = hc_word & (~hc_word + 1);
    #[allow(deprecated)]
    let (_, hc_low) = core::integer::u128_wide_mul(hc_bit, 0x1061438916347932a5cd9d3ead7b77f);
    hc_offset + *HC_INDEX.span().at((hc_low / 0x2000000000000000000000000000000).try_into().unwrap())
}


pub fn log_2(mut x: u256) -> u8 {
    assert(x > 0, 'undefined');

    let mut r: u8 = 0;

    if x >= 0x100000000000000000000000000000000 {
        x /= 0x100000000000000000000000000000000;
        r += 128;
    }
    if x >= 0x10000000000000000 {
        x /= 0x10000000000000000;
        r += 64;
    }
    if x >= 0x100000000 {
        x /= 0x100000000;
        r += 32;
    }
    if x >= 0x10000 {
        x /= 0x10000;
        r += 16;
    }
    if x >= 0x100 {
        x /= 0x100;
        r += 8;
    }
    if x >= 0x10 {
        x /= 0x10;
        r += 4;
    }
    if x >= 0x4 {
        x /= 0x4;
        r += 2;
    }
    if x >= 0x2 {
        r += 1;
    }
    r
}

/// @dev Returns `ln(x)`, denominated in `WAD`.
/// Credit to Remco Bloemen under MIT license: https://2π.com/22/exp-ln
/// Note: This function is an approximation. Monotonically increasing.
pub fn ln_wad(mut x: u256) -> i128 {
    let r: u8 = log_2(x);
    let k = if r > 96 {
        let abs: u256 = (r - 96).into();
        x /= fast_power(2, abs);
        I257Impl::new(abs, false)
    } else {
        let abs: u256 = (96 - r).into();
        x *= fast_power(2, abs);
        I257Impl::new(abs, true)
    };

    // We leave p in 2**192 basis so we don't need to scale it back up for the division.
    // q is monic by convention.
    let mut q = x + 5573035233440673466300451813936;
    q = (q * x) / TWO_POW_96 + 71694874799317883764090561454958;
    q = (q * x) / TWO_POW_96 + 283447036172924575727196451306956;
    q = (q * x) / TWO_POW_96 + 401686690394027663651624208769553;
    q = (q * x) / TWO_POW_96 + 204048457590392012362485061816622;
    q = (q * x) / TWO_POW_96 + 31853899698501571402653359427138;
    q = (q * x) / TWO_POW_96 + 909429971244387300277376558375;

    let x: i257 = x.into();

    // Evaluate using a (8, 8)-term rational approximation.
    // p is made monic, we will multiply by a scale factor later.
    let mut p = x + 3273285459638523848632254066296.into();
    p = (p * x) / TWO_POW_96.into() + 24828157081833163892658089445524.into();
    p = (p * x) / TWO_POW_96.into() + 43456485725739037958740375743393.into();
    p = (p * x) / TWO_POW_96.into() - 11111509109440967052023855526967.into();
    p = (p * x) / TWO_POW_96.into() - 45023709667254063763336534515857.into();
    p = (p * x) / TWO_POW_96.into() - 14706773417378608786704636184526.into();
    p = p * x - (795164235651350426258249787498_u256 * TWO_POW_96).into();

    let mut r = p / q.into();
    r *= 1677202110996718588342820967067443963516166.into();
    r += 16597577552685614221487285958193947469193820559219878177908093499208371.into() * k;
    (r / 302231454903657293676544000000000000000000.into()).try_into().unwrap()
}

//! # Fast power algorithm

/// Calculate the base ^ power
/// using the fast powering algorithm
/// # Arguments
/// * ` base ` - The base of the exponentiation
/// * ` power ` - The power of the exponentiation
/// # Returns
/// * ` T ` - The result of base ^ power
/// # Panics
/// * ` base ` is 0
pub fn fast_power<
    T,
    +Div<T>,
    +Rem<T>,
    +Into<u8, T>,
    +Into<T, u256>,
    +TryInto<u256, T>,
    +PartialEq<T>,
    +Copy<T>,
    +Drop<T>
>(
    base: T, mut power: T
) -> T {
    assert(base != 0_u8.into(), 'invalid input');

    let mut base: u256 = base.into();
    let mut result: u256 = 1;

    loop {
        if power % 2_u8.into() != 0_u8.into() {
            result *= base;
        }
        power = power / 2_u8.into();
        if power == 0_u8.into() {
            break;
        }
        base *= base;
    };

    result.try_into().expect('too large to fit output type')
}
