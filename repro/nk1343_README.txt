NK1343 (internal compiler error): `for` over an Array[u8] PARAMETER, then push.
Found 2026-12-19 by taking the compiler's own NK2310 hint (pass a view piece[a..<b] to a
parameter declared Array[u8]).

Nikaia:  ca6f0cb8affd95a53371089b3a6880afc32053fa (develop, 0.0.1796)
Rust:    rustc 1.100.1 (20ddd0171 2026-11-25)
Where:   Debian bookworm container (docker.io/library/rust:1.100.1-bookworm), Linux x86-64

Files:
  nk1343_for_over_array_param.nika   the whole program (src/main.nika of a package whose
                                     nikaia.toml is: [package] name = "ice" version = "0.1.0")
  nk1343_output_full.txt             everything `nikaia build` printed, unfiltered

Command (run in the package directory):
  nikaia build
Exit code: 101

The key lines:
  error[NK1343]: Internal compiler error.
    --> src/main.nika:3:9       out.push(b)
    = note: Rustc output: mismatched types.
    = note: Method defined here.
    = note: Consider dereferencing the borrow.

What we think it is (a guess): the generated Rust iterates the Array[u8] by reference, so `b`
is &u8 where Vec::push wants u8.

It works when the same loop walks the array by index:
  let mut k = 0
  while k < more.len() {
      out.push(more[k])
      k += 1
  }
That version builds and prints 2.
