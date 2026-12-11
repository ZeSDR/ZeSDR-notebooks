#
# airpods_pairing.py: broadcast an Apple Proximity Pairing advertisement
# (the AirPods beacon) from TX1 on channels 37, 38 and 39, a marimo notebook
#
# Copyright (c) 2026 Milosch Meriac <meriac@bitqan.ae>
#    developed at Bitqan Systems Design (bitqan.ae)
#         From Idea to Manufacturable Product
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
# SPDX-License-Identifier: Apache-2.0
#

import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium", auto_download=["html"])


@app.cell
def _():
    import marimo as mo
    import numpy as np
    import matplotlib.pyplot as plt
    import time
    from scipy.signal import convolve, welch
    from scipy.signal.windows import gaussian

    from zesdr_client import Board
    from zesdr_client.iq import IQ
    from zesdr_client.radio import Radio

    return Board, IQ, Radio, convolve, gaussian, mo, np, plt, time, welch


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # BLE Apple Proximity Pairing advertisement → uint16 IQ

    The beacon AirPods broadcast: an Apple Continuity **Proximity Pairing** message
    (company ID `0x004C`), which pops up the pairing card on nearby iPhones. One 30-byte
    manufacturer AD fills the whole 31-byte payload, so there is no Flags or name. On channel
    37 (2402 MHz). LE 1M PHY: 1 Mbit/s, GFSK, BT = 0.5, ±250 kHz deviation.

    Sample rate is **4 Msps**, i.e. 4 samples per bit. 2 Msps would be the minimum
    for the ~1 MHz wide signal, but the board's AD9361 goes down only to 2.083 Msps
    without its FIR filter; 4 also makes the Gaussian shaping smoother.

    The advertisement goes out on all three advertising channels, 37, 38 and 39
    (2402, 2426 and 2480 MHz), each with its own whitening.
    """)


@app.cell
def _():
    FS = 4_000_000   # sample rate
    SPS = 4          # samples per bit
    CHANNEL = 37     # 2402 MHz: the channel the plots below show
    CHANNELS = {37: 2402e6, 38: 2426e6, 39: 2480e6}   # the advertising channels
    return CHANNEL, CHANNELS, FS, SPS


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## 1. Packet bytes
    One manufacturer-specific AD (type `0xFF`): Apple's company ID, then the Continuity
    Proximity Pairing message (type `0x07`, length 25) — device model `0x0220` (AirPods), the
    status and battery bytes, and a 16-byte encrypted tail. The PDU is `ADV_NONCONN_IND`
    with a random static address. Both the address and the tail are random, fresh per
    advertising event, as a real beacon's rotate; the plots below show one sample.

    `1e ff 4c00 07 19 07 0220 75aa30 0100 00 45 121212 …random…`
    """)


@app.cell
def _():
    import os

    def ad(ad_type, payload):
        return bytes([len(payload) + 1, ad_type]) + payload

    # Apple Continuity "Proximity Pairing" (0x07): the AirPods beacon. One 0xFF AD fills
    # the whole 31-byte payload (no Flags or name). The last 12 bytes of the message
    # (the encrypted tail) and the address are random, fresh per advertising event.
    _APPLE_HEAD = bytes.fromhex(
        "4c00"        # company ID 0x004C (Apple), little-endian
        "0719"        # Continuity: type 0x07 Proximity Pairing, length 0x19 = 25
        "07"          # prefix + model-length (7 bytes follow)
        "0220"        # device model 0x0220 = AirPods
        "75aa30"      # UTP / counter
        "0100"        # status
        "00"          # battery / colour status
        "45"          # status byte
        "121212"      # battery / lid
    )

    def random_address():
        # A BLE random static address: the top two bits of the most significant byte
        # set (0b11), transmitted least significant byte first.
        a = bytearray(os.urandom(6))
        a[0] |= 0xC0
        return bytes(a)[::-1]

    def build_pdu():
        adv_data = ad(0xFF, _APPLE_HEAD + os.urandom(12))    # random encrypted tail
        payload = random_address() + adv_data                # random address, LSB first
        return bytes([0x42, len(payload)]) + payload         # 0x42 = ADV_NONCONN_IND, TxAdd=random

    pdu = build_pdu()                                        # one sample for the plots below
    print(f"PDU ({len(pdu)} bytes): {pdu.hex(' ')}")
    return build_pdu, pdu


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## 2. Bits on air
    Preamble + access address `0x8E89BED6` + PDU + CRC-24. Every byte goes out LSB first.
    PDU and CRC are then XORed with the whitening sequence for the channel.
    """)


@app.cell
def _(CHANNEL, np, pdu):
    def to_bits(data):
        return np.unpackbits(np.frombuffer(data, np.uint8), bitorder="little")

    def crc24(data, crc=0x555555):
        for byte in data:
            for i in range(8):
                fb = ((crc >> 23) & 1) ^ ((byte >> i) & 1)
                crc = (crc << 1) & 0xFFFFFF
                if fb:
                    crc ^= 0x00065B
        return np.array([(crc >> (23 - k)) & 1 for k in range(24)], np.uint8)

    def whiten(bits, channel):
        lfsr = int(f"{channel:08b}"[::-1], 2) | 0x02
        out = bits.copy()
        for k in range(len(out)):
            if lfsr & 0x80:
                lfsr ^= 0x11
                out[k] ^= 1
            lfsr = (lfsr << 1) & 0xFF
        return out

    def packet_bits(pdu, channel):
        # Preamble, access address, the PDU and its CRC whitened for the channel.
        return np.concatenate([to_bits(b"\xAA"), to_bits(bytes.fromhex("D6BE898E")),
                               whiten(np.concatenate([to_bits(pdu), crc24(pdu)]), channel)])

    raw = np.concatenate([to_bits(pdu), crc24(pdu)])
    bits = packet_bits(pdu, CHANNEL)
    print(f"{len(bits)} bits = {len(bits)} µs on air")
    return bits, packet_bits, raw


@app.cell
def _(bits, plt, raw):
    _fig, _ax = plt.subplots(2, 1, figsize=(10, 3.5), sharex=True)
    _ax[0].step(range(len(raw)), raw, where="post")
    _ax[0].set_title("PDU + CRC before whitening")
    _ax[1].step(range(len(bits) - 40), bits[40:], where="post", color="C1")
    _ax[1].set_title("After whitening")
    _ax[1].set_xlabel("bit")
    _fig.tight_layout()
    _fig


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## 3. Gaussian frequency shaping
    Bits become ±1, are held for 2 samples, and pass through a Gaussian filter (BT = 0.5).
    The result is the instantaneous frequency: +250 kHz for a 1, −250 kHz for a 0.
    """)


@app.cell
def _(SPS, bits, convolve, gaussian, np):
    BT = 0.5
    sigma = np.sqrt(np.log(2)) / (2 * np.pi * BT) * SPS     # in samples
    g = gaussian(3 * SPS + 1, sigma)
    g /= g.sum()

    def gfsk_freq(b):
        # The instantaneous frequency of bits b, in Hz.
        return convolve(np.repeat(2.0 * b - 1.0, SPS), g, mode="same") * 250e3

    nrz = np.repeat(2.0 * bits - 1.0, SPS)
    freq = gfsk_freq(bits)
    return freq, gfsk_freq, nrz


@app.cell
def _(FS, SPS, freq, np, nrz, plt):
    _n = 40 * SPS
    _t = np.arange(_n) / FS * 1e6
    _fig, _ax = plt.subplots(figsize=(10, 3))
    _ax.step(_t, nrz[:_n] * 250, where="post", alpha=0.4, label="NRZ bits")
    _ax.plot(_t, freq[:_n] / 1e3, "o-", label="Gaussian filtered")
    _ax.set(xlabel="µs", ylabel="kHz", title="Frequency, first 40 bits (preamble + access address)")
    _ax.legend()
    _fig


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## 4. FM → IQ
    Integrating the frequency gives the phase. `exp(j·phase)` is the complex baseband.
    Each bit turns the phase by ±π/2, so ±π/8 per sample at 4 samples a bit.
    """)


@app.cell
def _(FS, freq, np):
    phase = 2 * np.pi * np.cumsum(freq) / FS
    iq = np.exp(1j * phase)
    return iq, phase


@app.cell
def _(FS, SPS, iq, np, phase, plt):
    _n = 40 * SPS
    _t = np.arange(_n) / FS * 1e6
    _fig, _ax = plt.subplots(1, 3, figsize=(12, 3.2))
    _ax[0].plot(_t, phase[:_n] / np.pi, "o-")
    _ax[0].set(xlabel="µs", ylabel="π rad", title="Phase")
    _ax[1].plot(_t, iq.real[:_n], "o-", label="I")
    _ax[1].plot(_t, iq.imag[:_n], "o-", label="Q")
    _ax[1].set(xlabel="µs", title="I and Q")
    _ax[1].legend()
    _ax[2].plot(iq.real, iq.imag, ".", ms=3)
    _ax[2].set(aspect="equal", title="IQ plane")
    _fig.tight_layout()
    _fig


@app.cell
def _(FS, iq, np, plt, welch):
    _f, _p = welch(iq, FS, nperseg=256, return_onesided=False)
    _i = np.argsort(_f)
    _fig, _ax = plt.subplots(figsize=(10, 3))
    _ax.plot(_f[_i] / 1e3, 10 * np.log10(_p[_i] / _p.max()))
    _ax.set(xlabel="kHz from 2402 MHz", ylabel="dB", ylim=(-50, 3), title="Spectrum")
    _ax.grid(alpha=0.3)
    _fig


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## 5. Save as uint16
    The packet alone, no silence around it: scale to 70 % of full scale, shift to offset
    binary (0 → 32768) and interleave `I, Q, I, Q, ...`.
    """)


@app.cell
def _(np):
    def to_offset_binary(x, dtype=np.uint16, amplitude=0.7):
        """Complex samples in [-1, 1] -> interleaved I,Q in offset binary."""
        info = np.iinfo(dtype)
        mid = (info.max + 1) // 2                         # 32768 for uint16
        inter = np.empty(2 * len(x))
        inter[0::2], inter[1::2] = x.real, x.imag
        return np.clip(np.round(inter * amplitude * (mid - 1) + mid), info.min, info.max).astype(dtype)

    return (to_offset_binary,)


@app.cell
def _(FS, iq, to_offset_binary):
    FILENAME = f"airpods_pairing_2402MHz_{FS / 1e6:g}Msps_u16.iq"
    signal = iq
    out = to_offset_binary(signal)
    out.tofile(FILENAME)
    print(f"{len(signal)} samples, {out.nbytes} bytes -> {FILENAME}")
    return (out,)


@app.cell
def _(FS, np, out, plt):
    _t = np.arange(len(out) // 2) / FS * 1e6
    _fig, _ax = plt.subplots(figsize=(10, 3))
    _ax.plot(_t, out[0::2], lw=0.6, label="I")
    _ax.plot(_t, out[1::2], lw=0.6, label="Q")
    _ax.set(xlabel="µs", ylabel="uint16", title="Final uint16 samples")
    _ax.legend()
    _fig


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## 6. On the air
    The board transmits the advertisement on TX1, on each advertising channel in turn: the
    LO moves to the channel, and the burst goes out at once, split into IQ packets that play
    back to back. The three channels share the one LO, so it moves on only once the burst has
    been sent: an event takes about 3 × 29 ms, within its 100 ms. Transmit
    only: the receiver is never switched on. **TX1 at 10 dB attenuation**
    is about +8.5 dBm into the antenna (+21.5 dBm at 0 dB, the burst at 70 % of full scale),
    a little more than a typical BLE device sends: an antenna must be on TX1. **Never above
    -50 with TX1 cabled to RX1**, which takes +2.5 dBm at most.

    An advertising event every 100 ms for 10 s: the packet on channel 37, 38 and 39, with a
    fresh random address and encrypted tail each event.
    """)


@app.cell
def _(Board, FS, Radio):
    TX_GAIN = -10        # dB: TX1's attenuation, about +8.5 dBm into the antenna. With TX1
                         # cabled to RX1: -50 or lower (RX1 takes +2.5 dBm at most).
    radio = Radio(Board.connect()).__enter__()   # The lease: the chip powered while the notebook runs.
    radio.init("1r1t", rx=1, tx=1)
    radio.tx.rate = FS
    radio.tx.bandwidth = 2e6
    radio.tx.gain = TX_GAIN

    print(f"rate {radio.tx.rate / 1e6:.3f} Msps, bandwidth {radio.tx.bandwidth / 1e6:.2f} MHz, TX1 {radio.tx.gain[0]:.2f} dB")

    return (radio,)


@app.cell
def _(FS, gfsk_freq, np, packet_bits):
    def burst(pdu, channel):
        # The channel's packet alone, no silence, as complex baseband at 70 % of full
        # scale; between packets the board sends zeros by itself.
        phase = 2 * np.pi * np.cumsum(gfsk_freq(packet_bits(pdu, channel))) / FS
        return (0.7 * np.exp(1j * phase)).astype(np.complex64)

    return (burst,)


@app.cell
def _(CHANNELS, IQ, build_pdu, burst, radio, time):
    link = IQ(radio).__enter__()        # Slot 1 to this notebook's socket, until link.close().
    link.stream_tx(True)                # TX1 and its amplifier on.

    _events = 0
    _end = time.monotonic() + 10
    while time.monotonic() < _end:
        _pdu = build_pdu()              # a fresh random address and tail each event.
        for _channel, _f in CHANNELS.items():
            radio.tx.lo = _f
            _x = burst(_pdu, _channel)
            link.transmit(_x)
        _events += 1
        time.sleep(0.1)
    link.stream_tx(False)
    print(f"{_events} advertising events in 10 s")
    return (link,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 7. Close Link
    """)


@app.cell
def _(link, radio):
    link.close()
    radio.__exit__(None, None, None)    # The lease given back: the radio powered down.
    radio.board.close()


if __name__ == "__main__":
    app.run()
