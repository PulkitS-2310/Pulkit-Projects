# COM S 3520 · Operating Systems

Pulkit Saxena · Iowa State University · Fall 2026

| Project | Implementation | Report |
| --- | --- | --- |
| [1A · xv6 user program](Project1A/) | [about.c](Project1A/user/about.c) prints the student name and an optional argument. | [Assignment](Project1A/Assignment%201A.pdf) |
| [1B · System calls and priority scheduling](Project1B/) | [Process management](Project1B/kernel/proc.c), [logging tests](Project1B/user/logtest.c) and [nice tests](Project1B/user/nicetest.c) | [Notebook](Project1B/Notebook.pdf) |
| [1C · CPU scheduling](Project1C/) | [Scheduling policies](Project1C/kernel/policy.c) and [workload runner](Project1C/tools/run_wl.py) for round robin, priority, MLFQ and stride experiments | [Notebook](Project1C/Notebook.pdf) |
| [2 · Concurrent journaling](Project2/) | [Journal](Project2/journal.c), [simulated block service](Project2/blockservice.c) and [tests](Project2/tests.c) | [Notebook](Project2/Notebook.pdf) |

## Running the projects

- **1A** — Add the source to xv6 under `user/`, register `$U/_about` in `UPROGS` and run `about test` in the xv6 shell.
- **1B and 1C** — Each directory contains its own xv6 source tree. With the RISC-V toolchain and QEMU installed, run `make qemu` from the selected project directory. Project 1C includes CSV measurements alongside the Makefile.
- **2** — Copy the three submitted C files into the matching course starter tree, which supplies the headers, test harness and Makefile. Run `make tests` followed by `./tests`.

The xv6 distributions include their original [1B license](Project1B/LICENSE) and [1C license](Project1C/LICENSE).
