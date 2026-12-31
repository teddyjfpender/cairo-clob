use clober_cairo::utils::constants::{MASK_62, TWO_POW_62};

pub fn get_u62(packed: felt252, mut n: u8) -> u64 {
    assert(n < 4, 'Index out of bounds');
    let mut _packed: u256 = packed.into();
    if TWO_POW_62 == 0x4000000000000000 && MASK_62 == 0x3fffffffffffffff {
        if n == 0 {
            return (_packed.low & 0x3fffffffffffffff).try_into().unwrap();
        }
        if n == 1 {
            core::gas::withdraw_gas().expect('Out of gas');
            return ((_packed.low / 0x4000000000000000) & 0x3fffffffffffffff).try_into().unwrap();
        }
        if n == 2 {
            return ((_packed.low / 0x10000000000000000000000000000000) + (_packed.high & 0x3ffffffffffffff) * 0x10).try_into().unwrap();
        }
        {
            return ((_packed.high / 0x400000000000000) & 0x3fffffffffffffff).try_into().unwrap();
        }
    }
    core::gas::withdraw_gas().expect('Out of gas');
    while n > 0 {
        _packed /= TWO_POW_62.into();
        n -= 1;
    }
    (_packed & MASK_62.into()).try_into().unwrap()
}

pub fn update_62(packed: felt252, mut n: u8, value: u64) -> felt252 {
    assert(value < TWO_POW_62, 'Invalid value');
    assert(n < 4, 'Index out of bounds');
    let mut _packed: u256 = packed.into();
    if TWO_POW_62 == 0x4000000000000000 && MASK_62 == 0x3fffffffffffffff {
        let hc_new: u128 = value.into();
        if n == 0 {
            core::gas::withdraw_gas().expect('Out of gas');
            let hc_result = u256 {
                low: (_packed.low & 0xffffffffffffffffc000000000000000) | hc_new,
                high: _packed.high,
            };
            return hc_result.try_into().unwrap();
        }
        if n == 1 {
            core::gas::withdraw_gas().expect('Out of gas');
            let hc_result = u256 {
                low: (_packed.low & 0xf0000000000000003fffffffffffffff) | (hc_new * 0x4000000000000000),
                high: _packed.high,
            };
            return hc_result.try_into().unwrap();
        }
        if n == 2 {
            core::gas::withdraw_gas().expect('Out of gas');
            let hc_result = u256 {
                low: (_packed.low & 0xfffffffffffffffffffffffffffffff) | ((hc_new & 0xf) * 0x10000000000000000000000000000000),
                high: (_packed.high & 0xfffffffffffffffffc00000000000000) | (hc_new / 0x10),
            };
            return hc_result.try_into().unwrap();
        }
        {
            core::gas::withdraw_gas().expect('Out of gas');
            let hc_result = u256 {
                low: _packed.low,
                high: (_packed.high & 0xff0000000000000003ffffffffffffff) | (hc_new * 0x400000000000000),
            };
            return hc_result.try_into().unwrap();
        }
    }
    core::gas::withdraw_gas().expect('Out of gas');
    let mut data: u256 = value.into();
    let mut mask: u256 = MASK_62.into();
    while n > 0 {
        data *= TWO_POW_62.into();
        mask *= TWO_POW_62.into();
        n -= 1;
    }
    ((_packed & ~mask) + data).try_into().unwrap()
}

pub fn add_u62(packed: felt252, n: u8, value: u64) -> felt252 {
    assert(n < 4, 'Index out of bounds');
    update_62(packed, n, get_u62(packed, n) + value)
}

pub fn sub_u62(packed: felt252, n: u8, value: u64) -> felt252 {
    assert(n < 4, 'Index out of bounds');
    update_62(packed, n, get_u62(packed, n) - value)
}

pub fn sum_u62(packed: felt252, mut s: u8, e: u8) -> u64 {
    core::gas::redeposit_gas();
    assert(e <= 4, 'Index out of bounds');
    let mut packed: u256 = packed.into();
    if TWO_POW_62 == 0x4000000000000000 && MASK_62 == 0x3fffffffffffffff {
        let mut hc_sum: felt252 = 0;
        if s <= 0 && e > 0 {
            let hc_lane: u128 = packed.low & 0x3fffffffffffffff;
            hc_sum += hc_lane.into();
        }
        if s <= 1 && e > 1 {
            let hc_lane: u128 = (packed.low / 0x4000000000000000) & 0x3fffffffffffffff;
            hc_sum += hc_lane.into();
        }
        if s <= 2 && e > 2 {
            let hc_lane: u128 = (packed.low / 0x10000000000000000000000000000000) + (packed.high & 0x3ffffffffffffff) * 0x10;
            hc_sum += hc_lane.into();
        }
        if s <= 3 && e > 3 {
            let hc_lane: u128 = (packed.high / 0x400000000000000) & 0x3fffffffffffffff;
            hc_sum += hc_lane.into();
        }
        return hc_sum.try_into().unwrap();
    }
    let mut n: u8 = 0;
    let mut sum: u64 = 0;
    while n < e {
        if n >= s {
            sum += (packed & MASK_62.into()).try_into().unwrap();
        }
        packed /= TWO_POW_62.into();
        n += 1;
    }
    sum
}
