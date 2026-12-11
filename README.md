# ZeSDR-notebooks

[![build](https://github.com/ZeSDR/ZeSDR-notebooks/actions/workflows/build.yml/badge.svg)](https://github.com/ZeSDR/ZeSDR-notebooks/actions/workflows/build.yml)

[marimo](https://marimo.io) notebooks on a [ZeSDR](https://zesdr.org) board (the
MicroPhase AntSDR E200 or the PlutoSky R2 running ZeSDR's firmware), from its microSD card: open
`https://zesdr-XXXX.local/notebooks/` in a browser and drive the radio with Python, numpy, scipy
and matplotlib. Set the frequencies, rates, gains and power, receive and send IQ samples, read
spectra from the gateware. marimo's notebooks are plain Python files (`.py`), kept on the board.

It sits on the [ZeSDR-Python template](https://github.com/ZeSDR/ZeSDR-Python), whose
[`installer.py`](installer.py) takes ZeSDR's released card from
[zesdr.org](https://zesdr.org/sdcard.html) and installs this repository's application into it: the
same radio server, the same address and password, the notebooks beside it. What is this
repository's own is the notebooks' part alone: [`app/`](app), [`packages.yaml`](packages.yaml),
its tests and this page. The template's README describes the installer.

## The example: the loop's delay

[`loopback.py`](app/root/usr/share/notebooks/examples/loopback.py) measures how long a sample takes from TX1 to RX1 over a cable, to a
fraction of a sample. It checks the cable on the 2.4 GHz band from the gateware's spectrum
engine, with TX1's tone in it, then sends 100 single packets in full duplex. Receive and transmit
share one sample counter, so each reply lines up with its packet to the sample. The average of the
replies has 20 dB less noise. Its figures, run on an R2, TX1 to RX1 through a 10 dB attenuator:

![The 2.4 GHz band from 2.39 to 2.50 GHz, the noise around -90 dBFS and TX1's tone 56 dB above it at 2441.92 MHz](docs/images/band.png)

![One reply's pulse in its noise beside 100 replies averaged, and the averaged cross-correlation peaking at 44.1 samples](docs/images/pulse.png)

![The delays of 100 single packets around 717.8 ns, a spread of 0.31 ns](docs/images/delays.png)

The delay was 44.103 samples (717.8 ns at 61.44 MSPS); the radio server's own `loopdelay`
measured 44.25 with its sinc pulse. 100 packets take 0.8 s.

## Step by step

### 1. The card

Make it from ZeSDR's latest release, on GitHub (every run keeps both boards' cards) or on your
own Linux computer:

```sh
git clone --depth 1 https://github.com/ZeSDR/ZeSDR-notebooks.git
cd ZeSDR-notebooks
make depend builder                  # once: podman, qemu, ZeSDR (shallow), its builder image
make card BOARD=plutosky_r2          # or antsdr_e200
```

It ends with `build/zesdr-sdcard-plutosky_r2-<version>-notebooks.zip`. Unzip it onto the root
of a FAT32 microSD card (SDHC, 32 GB at most):

```sh
unzip build/zesdr-sdcard-plutosky_r2-<version>-notebooks.zip -d /media/$USER/<card>/
sync
```

The card is ZeSDR's own, with the notebooks in its radio server's container: a board new to
ZeSDR boots from it as from the released card ([ZeSDR's
README](https://github.com/ZeSDR/ZeSDR#from-a-microsd-card-then-for-good)).

### 2. Cable TX1 to RX1

For the example, join the R2's TX1 to its RX1 with SMA cables through a 10 dB attenuator, as for
the figures above:

```mermaid
flowchart LR
    TX1["TX1<br/>about -28.5 dBm"] -- SMA --> A1["10 dB attenuator"] -- SMA --> RX1["RX1<br/>about -38.5 dBm"]
```

The notebook transmits at 50 dB below TX1's maximum, about -28.5 dBm; through the attenuator about
-38.5 dBm reaches RX1, 41 dB below the +2.5 dBm it takes at most. A plain cable stays within that
limit too (31 dB below it); the attenuator adds margin and gives the level of the figures.

### 3. The web password, once

The board's page and the notebooks share one password, the board's web password. Set it over
SSH (or `console.py provision --web-password` over the serial console):

```sh
ssh zesdr@zesdr-XXXX.local 'sudo zesdr-credential password set' < password.txt
```

### 4. Open the notebooks

Open `https://zesdr-XXXX.local/notebooks/`, by the board's name (marimo refuses another address).
The browser warns once about the certificate, which the board made itself: compare its SHA-256
fingerprint with `ssh zesdr@zesdr-XXXX.local sudo zesdr-credential fingerprint`, then accept it.
Any user name and the web password let you in. The page answers as soon as the radio server
runs; marimo behind it a little later.

### 5. Run the notebook

Open [`loopback.py`](app/root/usr/share/notebooks/examples/loopback.py) and run it (**Run all**, or each cell). It does not run by itself when it is
opened, as it drives the radio and transmits. It takes about half a minute.

## Where things are

| On the board | What |
|---|---|
| `https://zesdr-XXXX.local/notebooks/` | marimo, through the radio server, which passes it everything below `/notebooks` after the web password |
| `/persistent/apps/zesdr-server/notebooks/` | the notebooks: the examples copied there at the first start, yours beside them, kept in the board's flash across restarts, card changes and updates |
| `/usr/share/notebooks/examples/` | the examples as the card has them; one deleted from the folder above comes back at the next start |
| `/media/temp` | scratch space, up to 64 MiB, gone when the container stops: the caches of matplotlib and jedi, linked there at the start from the card's, so that they take none of its RAM |
| `zesdr` | the radio server's command line, in marimo's terminal: `zesdr status`, `zesdr help` |

## Good to know

- **The radio** is the radio server's, and one program's at a time: a notebook's
  `Radio(Board.connect())` takes the lease, and gives it back, the radio powered down, when its
  kernel ends. Another notebook, `zesdr` in the terminal or the board's own page waits for it
  meanwhile.
- **The notebooks' folder is small.** The board's store is the flash beyond its image, shared
  with the radio server's keys: notebooks as `.py` files fit, recordings do not (`/media/temp`,
  or off the board).
- **Built for the board.** Alpine's armv7 packages (Thumb-2, VFPv3, OpenSSL with NEON), msgspec
  compiled for the Cortex-A9 with NEON, the root stripped. marimo's GitHub Copilot server is
  left out (`remove:` in [`packages.yaml`](packages.yaml)): it needs Node.js, which the board has not.
- **Caches** that a notebook would otherwise make at every start are made with the card:
  matplotlib's font list and jedi's parsed modules for completion ([`app/warm.py`](app/warm.py)).
- **Memory** is the board's: about 430 MiB for Linux, marimo and the kernel on the E200. A
  million complex64 samples are 8 MiB.

## Tests

`make test`: the installer's (the template's), the notebooks' application and the notebooks
themselves. With the card running on a board:

```sh
ZESDR_BOARD=zesdr-XXXX.local ZESDR_WEB_PASSWORD=... python3 -m unittest tests.test_board
```

checks the password, marimo through the radio server, its WebSocket from the board's name and
not from elsewhere, and `zesdr_client` and `zesdr` inside the container over SSH.

## Licence

Apache-2.0 ([LICENSE](LICENSE)). The card carries Alpine Linux's packages, PyPI's (marimo,
msgspec and others) and ZeSDR's release under their own licences, among them GPL software
(BusyBox, readline): whoever gives a card to others offers its corresponding source. Developed
with the help of Anthropic's Claude Code.
