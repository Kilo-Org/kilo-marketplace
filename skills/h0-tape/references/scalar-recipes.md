# Native-checked u64 recipes

Use these named function exports as starting points when their contracts match the task. They are scalar functions for inclusion in a program with its own entrypoint, not standalone CLI applications. Arguments and results are u64; select individual functions and avoid duplicate names in the destination.

## Adapt the destination contract

A recipe's header names that example and declares its arguments. When a task requests a different export, keep the destination name and argument count. Translate the full requested result; a related recipe can cover only part of the task.

For example, rotating `a` left by `b` uses `2rotate_left |SabTa-64b`. A task requesting `rotate_xor(a,b,c)` needs a three-argument header and XOR around the rotation expression:

```h0
3rotate_xor ^|SabTa-64bc
```

Here `^` consumes the complete rotation and `c`. Appending a separate `^c` to the two-argument recipe does not supply that expression or bind the third argument. Check the destination header and prefix operand structure before building. This example passed 128 sampled native Windows x64 cases; it is a worked adaptation, not evidence that a model can perform the task.

## Wrapping, saturation and ordering

- `add_wrap`: Add modulo 2^64.
- `sub_wrap`: Subtract modulo 2^64.
- `mul_wrap`: Multiply modulo 2^64.
- `min_u64`: Unsigned minimum.
- `max_u64`: Unsigned maximum.
- `distance`: Unsigned absolute difference.
- `add_sat`: Add, saturating at u64 maximum.
- `sub_sat`: Subtract, saturating at zero.

```h0
2add_wrap +ab
2sub_wrap -ab
2mul_wrap *ab
2min_u64 ?<ab.a b
2max_u64 ?>ab.a b
2distance ?<ab.-ba -ab
2add_sat c+ab ?<ca.18446744073709551615 c
2sub_sat ?<ab.0 -ab
```

## Guarded division

- `div_zero`: Unsigned quotient; return zero for divisor zero.
- `mod_zero`: Unsigned remainder; return zero for divisor zero.
- `ceil_div`: Unsigned ceiling quotient; return zero for divisor zero.

```h0
2div_zero ?!b.0 /ab
2mod_zero ?!b.0 %ab
2ceil_div ?!b.0 +/ab!E%ab0
```

## Bit operations

- `rotate_left`: Rotate left by b modulo 64.
- `rotate_right`: Rotate right by b modulo 64.
- `mask_low`: Set the lowest a bits; saturate to all bits for a >= 64.
- `is_power_two`: Return one for a nonzero power of two, otherwise zero.
- `ones`: Count set bits.
- `parity`: Return the parity of the set-bit count.
- `clear_lowest`: Clear the lowest set bit; zero stays zero.

```h0
2rotate_left |SabTa-64b
2rotate_right |TabSa-64b
1mask_low ?Ga64.18446744073709551615 -S1a1
1is_power_two ?!a.0 !&a-a1
1ones Pa
1parity &Pa1
1clear_lowest &a-a1
```

## Bounds and average

- `clamp_u64`: Clamp a to inclusive bounds b,c; requires b <= c.
- `midpoint`: Floor of the unsigned average without overflowing.

```h0
3clamp_u64 ?<ab.b ?>ac.c a
2midpoint +&abT^ab1
```

## Contracts and replay

`add_wrap`, `sub_wrap` and `mul_wrap` wrap modulo 2^64; `add_sat` and `sub_sat` saturate. The guarded division recipes explicitly return zero for a zero divisor. Rotation counts are reduced modulo 64. `mask_low` saturates to all bits at 64 or above. `clamp_u64` requires ordered bounds `b <= c`; `midpoint` computes the floor of the mathematical average without overflowing.

The [cookbook ZIP](https://github.com/h0lang/h0/releases/download/v0.1.1/h0-scalar-cookbook-2026-12-09.zip) includes the generator, independent Python oracles, 20 JSONL records and a native test harness. u64 fixture values use decimal strings to preserve all bits in JSON clients. Replay needs Python 3.10+ and a native H0 seed compiler; no Python packages are required. The runner writes files in an existing directory.

Project-run validation used the same 100 edge/random fixtures per function on Windows x64 and Linux x64 under WSL: 2,000 cases per platform. A compiled wrong-result control was rejected on each. See the [verification record](https://github.com/h0lang/h0/releases/download/v0.1.1/h0-scalar-cookbook-2026-12-09-verification.json) and [archive checksums](https://github.com/h0lang/h0/releases/download/v0.1.1/h0-scalar-cookbook-2026-12-09-SHA256SUMS.txt). This sampled check does not establish arbitrary-input correctness, model accuracy or lower whole-task cost. Verify adaptations against the project's own requirements.
