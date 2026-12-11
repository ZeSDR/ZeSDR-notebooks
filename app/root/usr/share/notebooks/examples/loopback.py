#
# loopback.py: the loop's delay from TX1 to RX1, measured in a marimo
# notebook on the board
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
# A marimo notebook (cells as functions, each variable defined in one cell,
# its readers run again when it changes). It holds the radio's lease, through
# zesdr_client on the board's own socket, for as long as the notebook runs:
# the AD9361 is powered until its kernel ends, then powered down.
#
# marimo runs nothing when a notebook is opened (its default): it waits for
# Run, as this one drives the radio and transmits.

import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium")


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
        # The loop's delay, TX1 to RX1

        How long a sample takes from the board's transmit port **TX1** to its receive port
        **RX1** over a cable, to a fraction of a sample. It uses what makes ZeSDR's radio
        coherent: receive and transmit count the same samples (one sample counter), and in full
        duplex the board returns, for every packet it transmits, the samples it received at the
        same instants.

        **Before it runs:** join **TX1** to **RX1** with SMA cables through a 10 dB attenuator.
        TX1 transmits at 50 dB below its maximum, so about -38.5 dBm reaches RX1.
        """
    )
    return


@app.cell
def _():
    import time

    import marimo as mo
    import matplotlib.pyplot as plt
    import numpy as np

    from zesdr_client import Board
    from zesdr_client.bandplan import BandPlan
    from zesdr_client.iq import IQ
    from zesdr_client.radio import Radio
    return BandPlan, Board, IQ, Radio, mo, np, plt, time


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
        ## The settings

        - **1R1T at 61.44 MSPS**: one channel each way at the chip's top rate; a sample is
          16.3 ns.
        - **Both LOs at 2.44 GHz**, both RF bandwidths 0.6 of the rate.
        - **TX1 at 50 dB attenuation.** TX1's amplifier gives about +21.5 dBm at 0 dB, so 50 dB
          leaves about -28.5 dBm on the cable, 31 dB below the +2.5 dBm RX1 takes at most. Keep
          `TX_GAIN` at -50 or lower without an attenuator in the cable.
        """
    )
    return


@app.cell
def _(Board, Radio):
    LO = 2.44e9
    RATE = 61.44e6
    BANDWIDTH = 0.6 * RATE
    TX_GAIN = -50        # dB: TX1's attenuation. Never above -50 without an attenuator.
    RX_GAIN = 20         # dB, manual
    assert TX_GAIN <= -50, "keep TX1 at 50 dB attenuation or more over a plain cable"

    radio = Radio(Board.connect()).__enter__()   # The lease: the chip powered while the notebook runs.
    radio.init("1r1t", rx=1, tx=1)      # RX1 and TX1, then the data port tuned.
    radio.rx.rate = RATE
    radio.rx.lo = radio.tx.lo = LO
    radio.rx.bandwidth = radio.tx.bandwidth = BANDWIDTH
    radio.rx.gain = RX_GAIN
    radio.tx.gain = TX_GAIN
    print(f"rate {radio.rx.rate / 1e6:.2f} MSPS, LOs {radio.rx.lo / 1e9:.4f} and "
          f"{radio.tx.lo / 1e9:.4f} GHz, bandwidths {radio.rx.bandwidth / 1e6:.1f} and "
          f"{radio.tx.bandwidth / 1e6:.1f} MHz, gains {radio.rx.gain[0]:.0f} and {radio.tx.gain[0]:.2f} dB")
    return BANDWIDTH, LO, RATE, RX_GAIN, TX_GAIN, radio


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
        ## The cable checked

        The 2.4 GHz band first, from the gateware's spectrum engine: it hops the receive LO
        across the band, a fast-lock profile each, and sends the spectrum of each (an FFT of
        8192 points made in the gateware), joined here into one, while the chip's own test tone goes out on TX1, 1.92 MHz above its
        LO. The tone must stand out of the band: without the cable only noise arrives.
        """
    )
    return


@app.cell
def _(BandPlan, LO, RATE, np, plt, radio):
    radio.rx.bandwidth = 56e6
    radio.request("stream_tx", on=True)     # TX1 and its amplifier on.
    radio.tone(1, 0)                    # 1/32 of the rate above the TX LO, at full scale.
    _plan = BandPlan.covering([(2.4e9, 2.49e9)], rate=RATE)
    with radio.spectrum(_plan) as _scans:
        _scan = _scans.scan()
    _f, _db = _scan.hz, _scan.db
    radio.tone()
    _tone = LO + RATE / 32
    _at = np.abs(_f - _tone) < 100e3
    _peak, _floor = _db[_at].max(), np.median(_db)
    if _peak - _floor < 20:
        raise RuntimeError("TX1's tone does not arrive: is TX1 joined to RX1?")
    _fig, _ax = plt.subplots(figsize=(10, 4))
    _ax.plot(_f / 1e9, _db, lw=0.6)
    _ax.axvline(_tone / 1e9, color="tab:red", lw=0.8, ls=":", label="TX1's tone")
    _ax.set(xlabel="frequency (GHz)", ylabel="dB",
            title=f"2.4 GHz band: TX1's tone {_peak - _floor:.0f} dB above the median")
    _ax.legend()
    _ax.grid(alpha=0.3)
    band = (_f, _db)                    # The cells after it run after it.
    _fig
    return (band,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
        ## The pulse

        One packet carries the whole measurement: a chirp across ±0.25 of the rate,
        Hamming-windowed, at the packet's start, then zeros for the delay to show in. In full
        duplex its reply has the received samples of the same instants, so the pulse's start is
        known to the sample.
        """
    )
    return


@app.cell
def _(BANDWIDTH, IQ, LO, RX_GAIN, band, np, plt, radio, time):
    assert band                         # After the band's scan, which shares the radio.
    radio.rx.lo = LO                    # Leaves the scan's fast-lock mode.
    radio.rx.bandwidth = BANDWIDTH
    radio.rx.gain = RX_GAIN
    iq = IQ(radio).__enter__()          # Slot 1 to this notebook's socket, until iq.close().
    iq.stream_duplex(True)
    iq.stream_rx(1)                     # Receive channel 1 (RX1) in the replies.
    iq.stream_tx(True)
    time.sleep(0.02)                    # The chains settle.

    SETS = 485                          # One packet of one channel.
    LENGTH = 256
    _t = np.arange(LENGTH)
    _f0, _f1 = -0.25, 0.25              # Of the rate.
    _phase = 2 * np.pi * (_f0 * _t + (_f1 - _f0) * _t ** 2 / (2 * LENGTH))
    pulse = (0.7 * np.hamming(LENGTH) * np.exp(1j * _phase)).astype(np.complex64)
    packet = np.zeros(SETS, np.complex64)
    packet[:LENGTH] = pulse

    _fig, _ax = plt.subplots(figsize=(10, 3))
    _ax.plot(packet.real, lw=0.8, label="I")
    _ax.plot(packet.imag, lw=0.8, label="Q")
    _ax.set(xlabel="sample", title="the packet sent")
    _ax.legend()
    _ax.grid(alpha=0.3)
    _fig
    return LENGTH, SETS, iq, packet, pulse


@app.cell
def _(SETS, np, pulse):
    N_FFT, UP = 1024, 32                        # At least 2 * SETS; 1/32-sample steps.
    _bins = np.fft.fftfreq(N_FFT) * N_FFT       # Signed bins.
    _fine = np.arange(-UP, UP + 1) / UP         # Within a sample of the peak.
    _near = np.exp(2j * np.pi * np.outer(_bins, _fine) / N_FFT).astype(np.complex64)
    _sent = np.conj(np.fft.fft(pulse, N_FFT)).astype(np.complex64)

    def delay_of(rx):
        # The pulse's delay in each reply (a row of rx), in samples: the peak of
        # the cross-correlation from one FFT, then the band-limited correlation
        # evaluated within a sample of it in 1/UP steps (the matrix made once),
        # and a parabola through the three highest.
        rx = np.atleast_2d(rx)
        spectrum = np.fft.fft(rx, N_FFT, axis=-1).astype(np.complex64) * _sent
        coarse = np.abs(np.fft.ifft(spectrum, axis=-1))[:, :SETS]
        i = np.argmax(coarse, axis=-1)
        c = np.abs((spectrum * np.exp(2j * np.pi * np.outer(i, _bins) / N_FFT).astype(np.complex64)) @ _near)
        j = np.clip(np.argmax(c, axis=-1), 1, 2 * UP - 1)
        rows = np.arange(len(c))
        left, top, right = c[rows, j - 1], c[rows, j], c[rows, j + 1]
        return i + _fine[j] + 0.5 * (left - right) / (left - 2 * top + right) / UP, coarse
    return (delay_of,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
        ## 100 packets

        Each packet is sent at once; as its reply comes in the next goes out, and the reply is
        worked on while that one is on its way. The replies are aligned by the sample counter,
        which coherence makes exact, so their sum keeps the pulse and loses the noise: 100
        replies averaged bring the noise down by 20 dB. Only the running sum is kept, and each
        reply's own delay.
        """
    )
    return


@app.cell
def _(LENGTH, RATE, SETS, delay_of, iq, np, packet, time):
    COUNT = 100
    _total = np.zeros(SETS, np.complex64)
    singles = np.empty(COUNT)
    first = None
    _lost, _started = 0, time.monotonic()
    iq.send(packet)
    _k = 0
    while _k < COUNT:
        try:
            _reply = iq.reply(SETS)
        except TimeoutError:                # Lost on the way: send again.
            _lost += 1
            iq.send(packet)
            continue
        if _k + 1 < COUNT:
            iq.send(packet)                 # The next one flies while this one is worked on.
        _total += _reply
        singles[_k] = delay_of(_reply)[0][0]
        first = _reply if first is None else first
        _k += 1
    _elapsed = time.monotonic() - _started
    average = _total / COUNT
    (delay,), (correlation,) = delay_of(average)

    def _dbfs(x):
        return 10 * np.log10(np.mean(np.abs(x) ** 2) + 1e-20)

    _tail = slice(LENGTH + 100, SETS)       # After the pulse: noise only.
    print(f"{COUNT} replies in {_elapsed:.1f} s ({_elapsed / COUNT * 1e3:.1f} ms each), {_lost} lost")
    print(f"delay {delay:.3f} samples, {delay / RATE * 1e9:.1f} ns")
    print(f"single packets: {np.median(singles):.3f} samples median, spread {singles.std():.4f} samples")
    print(f"noise: {_dbfs(first[_tail]):.1f} dBFS in one reply, {_dbfs(average[_tail]):.1f} dBFS averaged")
    return COUNT, average, correlation, delay, first, singles


@app.cell
def _(COUNT, average, correlation, delay, first, np, plt):
    _fig, _axes = plt.subplots(1, 2, figsize=(14, 4))
    _axes[0].plot(np.abs(first), lw=0.6, alpha=0.6, label="one reply")
    _axes[0].plot(np.abs(average), lw=1, label=f"{COUNT} averaged")
    _axes[0].set(xlabel="sample", ylabel="|x|", title="the received pulse")
    _axes[0].legend()
    _axes[1].plot(np.arange(correlation.size), correlation / correlation.max(), "o-", lw=0.8, ms=3)
    _axes[1].axvline(delay, color="tab:red", lw=0.8, ls=":")
    _axes[1].set(xlim=(delay - 8, delay + 8), xlabel="delay (samples)", title="cross-correlation, averaged")
    for _ax in _axes:
        _ax.grid(alpha=0.3)
    _fig.tight_layout()
    _fig
    return


@app.cell
def _(COUNT, RATE, delay, np, plt, singles):
    _ns = singles / RATE * 1e9
    _fig, _ax = plt.subplots(figsize=(10, 4))
    _ax.hist(_ns, bins=20, color="tab:blue", alpha=0.8)
    _ax.axvline(np.median(_ns), color="tab:orange", lw=1.2, label=f"median {np.median(_ns):.2f} ns")
    _ax.axvline(delay / RATE * 1e9, color="tab:red", lw=1.2, ls=":",
                label=f"averaged {delay / RATE * 1e9:.2f} ns")
    _ax.set(xlabel="delay TX1 to RX1 (ns)", ylabel="replies",
            title=f"{COUNT} single packets: spread {_ns.std():.2f} ns ({singles.std():.4f} samples)")
    _ax.legend()
    _ax.grid(alpha=0.3)
    _fig
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
        ## 10 000 replies, averaged in groups

        One reply is noisy; adding N replies before measuring makes the noise about √N times
        smaller, and adding costs one addition a reply where measuring costs FFTs. So here
        10 000 more replies are added in groups of 100, and only each group's average is
        measured: its delay, and the phase of the carrier that came back. Each group is then
        about 10 times (√100) less noisy than a single packet.

        Both are shown as the distance light travels: a delay as its time times the speed of
        light, a phase as its share of a wavelength (12.3 cm at 2.44 GHz, so 1 degree is
        341 µm).
        """
    )
    return


@app.cell
def _(LO, SETS, delay_of, iq, np, packet, pulse, time):
    GROUP, GROUPS = 100, 100
    _n = 1024
    _sent = np.conj(np.fft.fft(pulse, _n))

    def _phase_of(rx):
        # The carrier's phase at the correlation's peak, in degrees.
        _c = np.fft.ifft(np.fft.fft(rx, _n) * _sent)[:SETS]
        return np.degrees(np.angle(_c[np.argmax(np.abs(_c))]))

    group_delays, group_phases = np.empty(GROUPS), np.empty(GROUPS)
    _total = np.zeros(SETS, np.complex128)
    _started = time.monotonic()
    iq.send(packet)
    for _k in range(GROUP * GROUPS):
        _reply = iq.reply(SETS)
        if _k + 1 < GROUP * GROUPS:
            iq.send(packet)                 # The next one flies while this one is added.
        _total += _reply
        if (_k + 1) % GROUP == 0:           # A whole group: its average measured.
            _g = _k // GROUP
            group_delays[_g] = delay_of(_total / GROUP)[0][0]
            group_phases[_g] = _phase_of(_total / GROUP)
            _total[:] = 0
    _elapsed = time.monotonic() - _started
    print(f"{GROUP * GROUPS} replies in {_elapsed:.1f} s ({GROUP * GROUPS / _elapsed:.0f} a second), "
          f"{GROUPS} groups of {GROUP}, at {LO / 1e9:.2f} GHz")
    groups_done = True                      # The cells after it run after it.
    return GROUP, group_delays, group_phases, groups_done


@app.cell
def _(GROUP, RATE, group_delays, np, plt):
    # The delay of each group's average around their mean, as the distance
    # light travels in it (the speed of light, 299 792 458 m/s).
    _um = (group_delays - group_delays.mean()) / RATE * 299_792_458.0 * 1e6
    _fig, _ax = plt.subplots(figsize=(10, 4))
    _ax.hist(_um, bins=20, color="tab:blue")
    _ax.set(xlabel="deviation from the mean delay, as a distance (µm)", ylabel="groups",
            title=f"TX1 to RX1, averages of {GROUP} replies: spread {_um.std(ddof=1):.0f} µm, "
                  f"the mean of all to {_um.std(ddof=1) / np.sqrt(len(_um)):.0f} µm")
    _ax.grid(alpha=0.3)
    _fig
    return


@app.cell
def _(GROUP, LO, group_phases, np, plt):
    # The carrier's phase of each group's average as a share of a wavelength.
    _wavelength_um = 299_792_458.0 / LO * 1e6
    _deg = np.degrees(np.unwrap(np.radians(group_phases)))
    _um = (_deg - _deg.mean()) / 360 * _wavelength_um
    _fig, _ax = plt.subplots(figsize=(10, 4))
    _ax.hist(_um, bins=20, color="tab:green")
    _ax.set(xlabel="phase deviation, as a distance (µm)", ylabel="groups",
            title=f"the carrier's phase at {LO / 1e9:.2f} GHz, averages of {GROUP}: "
                  f"spread {_um.std(ddof=1):.0f} µm ({_deg.std(ddof=1):.2f} degrees)")
    _top = _ax.secondary_xaxis("top", functions=(lambda um: um / _wavelength_um * 360,
                                                 lambda deg: deg / 360 * _wavelength_um))
    _top.set_xlabel("degrees")
    _ax.grid(alpha=0.3)
    _fig
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
        ## Compared with the radio server's own measurement

        The radio server's `loopdelay` measures the same loop inside the server: 10 000 packets
        in full duplex for each of the port's configurations, many in flight at once, their replies
        summed and the delay estimated on the sum, its precision from 20 batches. It sets the chip
        up itself, and uses its own pulse, so its figure differs from this notebook's by a fraction
        of a sample; what to compare is how precisely each knows it.
        """
    )
    return


@app.cell
def _(LO, RX_GAIN, TX_GAIN, delay, groups_done, iq, radio):
    # The server measures through slot 1 bound for Linux, so this notebook's
    # IQ stream lets slot 1 go first; this cell runs after the groups.
    assert groups_done
    iq.close()
    radio.request("slot_linux", slot=1, port=6001)
    _reply = radio.request("loopdelay", rx_gain_mdb=RX_GAIN * 1000, tx_gain_mdb=round(TX_GAIN * 1000),
                           hz=int(LO))
    radio.request("slot_off", slot=1)

    # Each configuration's delay and its precision, then this notebook's.
    for _test in _reply.results:
        for _ch in _test.channels:
            print(f"{_test.config:>22}  RX{_ch.rx}: {_ch.delay_sets:.5f} samples ({_ch.delay_ns:.3f} ns) "
                  f"± {_ch.standard_error_sets:.5f}, {_test.summed} packets in {_test.elapsed_ms / 1000:.1f} s")
    print(f"{'this notebook':>22}  RX1: {delay:.5f} samples")
    return


if __name__ == "__main__":
    app.run()
