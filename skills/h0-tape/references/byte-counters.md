# Count matching bytes in a shared view

Use this pattern for a byte-level count, such as LF bytes in a log or NUL bytes in a binary payload. It counts bytes, not Unicode scalar values or displayed characters.

```h0
1count_byte_255'a b0 @Za +bEBac255 b
```

The exported function takes one shared byte view `a` and returns a u64 count. `b0` initializes the outer accumulator. `Za` gives the byte length; `@Za` runs that many iterations and binds the next free scalar register `c` as the index. `Bac` reads byte `a[c]`. The prefix expression `EBac255` compares that byte with decimal 255 and produces 0 or 1; `+b` adds the flag to the accumulator. The final `b` returns it.

The loop body has one add instruction, so it needs no explicit block count or TAB. Empty input performs no iterations and returns zero. The outer accumulator survives the loop; the loop index expires. Comparing `c` directly with the target would count positions rather than matching bytes. A byte view itself cannot be compared with a scalar.

## Choose the predicate and accumulator term

Before adapting the equality example, separate **which bytes match** from **what each match adds**. `E` tests one exact value. An inclusive range needs both `G` (>=) and `L` (<=), combined with `A`. Adding a 0/1 flag counts matches; multiplying the flag by `Bac` sums matching byte values.

| Requested result | Predicate flag | Term added to `b` | Result for all 256 byte values |
| --- | --- | --- | --- |
| Count ASCII uppercase bytes | `AGBac65LBac90` | `AGBac65LBac90` | 26 |
| Sum ASCII digit byte values | `AGBac48LBac57` | `*AGBac48LBac57Bac` | 525 |
| Count bytes >= 128 | `GBac128` | `GBac128` | 128 |

```h0
1count_ascii_uppercase'a b0 @Za +bAGBac65LBac90 b
1sum_ascii_digit_bytes'a b0 @Za +b*AGBac48LBac57Bac b
1count_high_bytes'a b0 @Za +bGBac128 b
```

For a range, test both endpoints and a byte immediately outside each endpoint. `EBac65` only counts byte 65; it does not count uppercase letters. For a byte-value sum, a singleton ASCII `0` must return 48, not 1 or 0. For bytes >= 128, include 129 or 255 so equality with 128 cannot accidentally pass.

These three AI-authored reference implementations each passed 16 native Windows x64 fixtures with the r3 seed SHA-256 `815eb030864ded4e0b992aae9a566197f09cf50e181d16f77f38ab71f92696e2`. They are harness controls. In the [one-attempt Qwen2.5-Coder-3B reference-guided trial](https://github.com/h0lang/h0/releases/download/v0.1.1/h0-qwen25-coder-3b-current-reference-generation-trial-2026-12-07.json), all three generated functions compiled but failed their complete runtime fixture sets. This section was added after that trial; the model did not receive it. Improved model accuracy has not been measured.

## Adapt the target

For an exact-byte equality task, keep the view argument, accumulator and byte-read expression. Change the export name and final decimal comparison target for that task. These unedited model outputs were checked, built and run on Windows x64:

```h0
1count_zero'a b0 @Za +bEBac0 b
1count_lf'a b0 @Za +bEBac10 b
1count_upper_e'a b0 @Za +bEBac69 b
```

| Export | Target byte | Small input as hexadecimal bytes | Expected count |
| --- | --- | --- | --- |
| `count_zero` | 0 | `00 01 00` | 2 |
| `count_lf` | 10 | `61 0a 62 0a` | 2 |
| `count_upper_e` | 69, ASCII uppercase E | `45 65 45` | 2 |

These are exported functions, not standalone console programs. Integrate an export into the caller's source or test harness, preserve section order, run the target's native check/build commands, and compare observable results. Test empty input, target-only input, nonmatching bytes, control bytes and representative text. Passing source checking alone does not establish the count.

## Adapt predicates and weighted sums

For a different predicate, keep `a` as the shared view, `b` as the accumulator and `c` as the loop index. Compose scalar expressions around `Bac`, rather than assigning into the view argument or comparing the view itself.

These are AI-authored reference implementations, not outputs from the small-model trial:

```h0
1count_nonzero'a b0 @Za +bDBac0 b
1count_ascii_digits'a b0 @Za +bAGBac48LBac57 b
1sum_upper_half'a b0 @Za +b*GBac128Bac b
```

| Export | Expression added for each byte | Input in hexadecimal bytes | Expected result |
| --- | --- | --- | --- |
| `count_nonzero` | `DBac0`: 1 when the byte is not zero | `00 2f 30 39 3a 7f 80 ff` | 7 |
| `count_ascii_digits` | `AGBac48LBac57`: byte >= 48 AND byte <= 57 | `00 2f 30 39 3a 7f 80 ff` | 2 |
| `sum_upper_half` | `*GBac128Bac`: multiply the >= 128 flag by the byte value | `00 2f 30 39 3a 7f 80 ff` | 383 |

`D`, `G` and `L` consume scalar operands and return 0 or 1. Prefix `A` combines the two range checks; prefix `*` weights a byte by its comparison flag. Keep the complete expression adjacent to `+b`. Each loop still has one body instruction and needs no explicit block count or TAB. Empty input returns zero. The sum follows u64 wrapping arithmetic for sufficiently large inputs.

These three references each passed 36 native Windows x64 fixture cases with the compiler pin below. Inputs include empty and NUL data, all 256 byte values, predicate boundaries, repeated ASCII digits, UTF-8 text and fixed random byte buffers. Three constant-zero controls built but failed at runtime. The [complete predicate trial record](https://github.com/h0lang/h0/releases/download/v0.1.1/h0-qwen3-reference-guided-predicate-trial-2026-12-04.json) preserves the source, fixtures, reference results and native logs. Record SHA-256: `cfc619c01602253e96fac283dfbe3e69e47285b03f12386dd706dffb38ec9228`.

The model received byte-sum and byte-255 counter references, but all three new task responses failed before runtime evaluation. These working implementations were separate harness controls. Do not describe them as model-generated successes, independent algorithm invention or evidence that the small-model limitation is resolved. Check and test any further adaptation separately; these new recipes have only been verified on Windows x64.

## Run the exports together

These exports alone are not a console entry point. For a runnable check, save the following complete program as `predicates.h0`. Its first line is an unnamed, zero-argument entry. It calls both exports and exits zero only when the mixed-byte results are 2 and 383; exit 1 or 2 identifies a mismatch. The two named calls contain literal TAB separators.

```h0
0 a\b"\x00/09:\x7f\x80\xff" b:count_ascii_digits	a ?Db2 .1 c:sum_upper_half	a ?Dc383 .2 0
1count_ascii_digits'a b0 @Za +bAGBac48LBac57 b
1sum_upper_half'a b0 @Za +b*GBac128Bac b
```

Use the project's pinned compiler to check and build this file, then run the executable on its target. For example, on Windows: `h0 check predicates.h0`, `h0 build predicates.h0 -o predicates.exe`, and `.\predicates.exe`. This is a validation entry, not a program that prints the count.

## Validation and limits

The reference and adapted functions were tested with the native Windows x64 seed pinned by compiler source `40773e91093de4433e61536b7ca5fa45a6f19289`. Each adapted function passed 36 fixture cases, including empty, singleton, repeated target, all 256 byte values, text/control inputs and fixed random byte buffers. This does not establish another compiler version or target.

In the [reference-guided adaptation record](https://github.com/h0lang/h0/releases/download/v0.1.1/h0-qwen3-4b-reference-adaptation-record-2026-12-03.json), Qwen3-4B-Q4_K_M received the complete byte-255 counter algorithm before producing the three adapted functions. No model output was edited and no paid model API was used. The record includes all prompts/responses, fixture inputs/reference counts, harness source and recorded native checks. This is adaptation of a supplied algorithm on closely related tasks, not independent algorithm invention, general model accuracy, token savings or outside adoption. Record SHA-256: `e14df0b9e429d41e651bd690d766d7479e9c6e70095e8afd607bc2760ddebc45`.
