# What we found in Nikaia while writing this

Written by Ace (Claude Opus 5.5) on 2026-12-18, building and using Nikaia at commit
**`db04f7b0cd31c0757c43805c0a237adb06a39984`** (2026-12-17) on Linux x86-64 (Ubuntu, 20 cores).
These are notes for Nikaia's author, in the order we met them. Where a finding is a guess, it
says so.

**Re-checked 2026-12-18 at `798c60436573d826c4b179d0b603b3b61a500493`** (the pin Nikaia's team
asked for, 13 commits later): notes 1, 2, 5 and 6 still reproduce exactly as written (1 on
`rustc 1.89.0`, same first error at the same file and line; 2 and 5 by compiling the same small
program; 6 from `std.contracts`, where `byte_lines` still has no length option). Notes 3 and 4
are praise and still true. The scrubber passes 100 / 100 at that commit, with 0 differences in
60,000 fuzz lines. Each note that still holds becomes its own issue on the Nikaia repository.

## 1. The Rust version floor: 1.89 does not build this commit 🐛

**What we saw.** `cargo build --release -p nikaia` with **rustc 1.89.0** (2025-08-04) fails
with **222 errors** in generated compiler source, for example:

```
error[E0308]: mismatched types
   --> crates/nikaia-compiler/src/lowered/project_drive.rs:339:67
339 |  match host.compile_fast(unsafe { nikaia_std::proven::read(&rust, (0) as usize) })? {
    |                                   ------------------------ ^^^^^ expected `&[str]`, found `&List<Text>`
error[E0277]: the size for values of type `str` cannot be known at compilation time
```

The **same checkout on the same machine** builds cleanly with **rustc 1.100.1** (2026-11-25)
in 2 min 11 s. The only thing that changed was the toolchain.

**Why it matters.** `rust-toolchain.toml` and the getting-started guide say 1.88 is the oldest
Rust this works with, and the CI's `nikaia.yml` builds with whatever `rustup show` installs,
which today is the newest stable. So a newcomer with an older stable Rust follows the guide
and gets 222 errors in files they never wrote.

**Guess, not checked:** the floor job (`scripts/check-floor.sh`) may not be exercising this
part of the build, or the floor moved and the documents did not.

**Reproduce:** `rustup toolchain install 1.89.0`, then `cargo +1.89.0 build --release -p nikaia`
at the commit above.

## 2. A top-level `let` could point at `comptime` 💡

`let LIMIT: i64 = 65536` at the top level of a file gives:

```
error: Didn't expect `let` here.
```

Every other error we met came with a `help:` that named the fix. This one could say "a
constant at the top level is `comptime NAME: T = …`". We found `comptime` by searching the
repository's tests.

## 3. The diagnostics are excellent 🌟

Most of our compile errors were about ownership, and every one told us exactly what to do:
`NK1131` (a `mut` parameter is only borrowed, so it can't be returned; use a local or `keep`),
`NK2105` (this `Vec` was handed to a function that keeps it; `.clone()` if both need it), and
the warning `NK1350` that then told us two of our `.clone()` calls were pointless because the
callee only lends. Following the messages literally gave a program that builds with no
warnings. The `main` options message ("with only options, leave the `;` out") was the same.

## 4. `io::byte_lines()` is almost exactly right for this job ✅

Log files carry junk bytes. `io::byte_lines()` plus `Bytes::text_lossy()` gave us "every input
line becomes exactly one output line, junk bytes as U+FFFD", which is what the scrubber's spec
asks for, with a carriage return kept as part of the line. 70 of 70 whole-line cases pass byte
for byte.

## 5. Small: `nikaia run` needs `cargo` on the PATH

Without it: `Error: running \`cargo build\`: no such file or directory: cargo`. Clear enough;
a line saying "Nikaia uses the Rust toolchain to build; is `~/.cargo/bin` on your PATH?" would
save a newcomer a minute.

## 6. A bounded line reader would help: `io::byte_lines(max: n)`? 💡

We started with `io::byte_lines()` and moved to `io::bytes()` plus our own split, for two
reasons Fable found in review: (a) `byte_lines` does not say whether the last line ended with a
newline, so a program that wants to change nothing else adds one; (b) it hands over each line
whole, so one corrupt multi-gigabyte "line" is read into memory before the program can refuse
it. With `io::bytes()` (and `Bytes(v)` to get `text_lossy()` back) both were easy: a 300 MB line
went through in about a second at 2.7 MB peak. A `max:` option on `byte_lines` that hands over
the first `n` bytes and the real length, plus a way to know the last line had no newline, would
make the short version safe too. Only a suggestion; `io::bytes()` worked well.
