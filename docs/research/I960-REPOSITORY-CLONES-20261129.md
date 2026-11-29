# Local Git clones for i960 research

The source repositories cited by [the research report](I960-RESEARCH-20261129.md) and [external sources catalogue](I960-EXTERNAL-SOURCES.md) have updateable clones under:

`/Users/mit/Documents/i960-research-library/repos/`

The machine-readable [clone manifest](/Users/mit/Documents/i960-research-library/metadata/repository-clones.json) records each upstream URL, checked-out commit, and sparse path. All 17 clones were checked for a clean working tree and the relevant source files. They use about 727 MB outside the project Git repository.

| Local directory under `repos/` | Checked-out revision | Checkout |
| --- | --- | --- |
| `gcc-i960-11.3.0` | `4e538c09cbc5` | Sparse i960 compiler backend |
| `binutils-i960-2.38` | `1b217f23b924` | Full tree |
| `i960_sbc` | `8fea66a7d133` | Full tree |
| `sim5` | `9896c8d126f4` | Full tree |
| `sim3` | `db6b271a49d6` | Full tree |
| `sim_ecore` | `af4f8c82292e` | Full tree |
| `i960-CTOOLS-with-NINDY` | `0d331fc55861` | Full tree, with its `binutils-gdb` submodule initialized at `626d04b4dfc5` |
| `ctools-binutils-gdb` | `626d04b4dfc5` | Sparse standalone submodule clone |
| `segamodel2-tools` | `787b58ff964c` | Full tree |
| `segarally95-recomp` | `b601713be457` | Full tree |
| `gcc-3.3.6-history` | `29c148d63d66` | Sparse historical i960 backend, GCC 3.3.6 tag |
| `rtems-4.6.6-history` | `55c936b88b57` | Sparse historical i960 CPU and BSP trees |
| `gdb-5.2-history` | `a11edd660855` | Sparse historical i960 simulator and debugger |
| `mame-i960-current` | `b3e964c2f12e` | Sparse i960 CPU core |
| `linux-mylex-current` | `4f069ab1ec24` | Sparse Mylex driver and SCSI docs |
| `netbsd-i80321-history` | `584aedd8fbda` | Sparse NetBSD 5 XScale/i80321 register and driver tree |
| `freebsd-mly-history` | `5381b89e043e` | Sparse FreeBSD 8.0 Mylex `mly` driver |

The GCC clone also has `refs/research/i960-removal` at commit `a4a4b1d36476`; the GDB/binutils clone has `refs/research/i960-syscall-drop` at `d485f8c7c241`. These preserve two historical commits cited by the report.

All clones are shallow to keep the local copy manageable. The sparse working trees contain the named code, while Git can fetch other paths or history when needed:

```sh
cd /Users/mit/Documents/i960-research-library/repos/gcc-3.3.6-history
git sparse-checkout add gcc/testsuite
git fetch --unshallow
```

The separate downloaded archives and Intel manuals remain in the [download inventory](I960-DOWNLOAD-INVENTORY-20261129.md). The CMU GNU/960 website is not a Git repository and its crawl rules prevent a bulk mirror, so it is not represented by a clone. No firmware or card was changed.
