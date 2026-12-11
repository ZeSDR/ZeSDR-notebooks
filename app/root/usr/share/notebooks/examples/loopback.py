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
# the AD9361 is powered until its kernel ends, then powered down. The
# measurement is the radio server's loopdelay: every reply is summed and
# measured inside the server, and the notebook draws what it returns.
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
        same instants. The radio server does the whole measurement, thousands of packets a
        second; this notebook asks for it and draws what comes back.

        **Before it runs:** join **TX1** to **RX1**, and **TX2** to **RX2** for their own
        figures, each with SMA cables through a 10 dB attenuator. Each TX transmits at 50 dB below
        its maximum, so about -38.5 dBm reaches its RX.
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
    from zesdr_client.radio import Radio
    return BandPlan, Board, Radio, mo, np, plt, time


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
        ## The settings

        - **1R1T at 61.44 MSPS**: one channel each way at the chip's top rate; a sample is
          16.3 ns.
        - **Both LOs at 1575.42 MHz**, both RF bandwidths 0.6 of the rate.
        - **TX1 at 50 dB attenuation.** TX1's amplifier gives about +21.5 dBm at 0 dB, so 50 dB
          leaves about -28.5 dBm on the cable, 31 dB below the +2.5 dBm RX1 takes at most. Keep
          `TX_GAIN` at -50 or lower without an attenuator in the cable.
        """
    )
    return


@app.cell
def _(Board, Radio):
    LO = 1575.42e6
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

        The band around the carrier first, from the gateware's spectrum engine: it hops the receive LO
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
    _plan = BandPlan.covering([(LO - 45e6, LO + 45e6)], rate=RATE)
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
            title=f"{LO / 1e6:.2f} MHz ± 45 MHz: TX1's tone {_peak - _floor:.0f} dB above the median")
    _ax.legend()
    _ax.grid(alpha=0.3)
    band = (_f, _db)                    # The cells after it run after it.
    _fig
    return (band,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
        ## 10 000 packets, measured in the radio server

        The radio server's `loopdelay` sends one packet again and again, a Hamming-windowed
        sinc pulse at its start, many in flight at once: as each reply comes in the next packet
        is already on its way. The replies are aligned by the sample counter, which coherence
        makes exact, and added up, so their sum keeps the pulse and loses the noise: adding N
        replies makes the noise about √N times smaller, and an addition is all a reply costs, so
        the server keeps up with the link.

        Here it adds 10 000 replies in 100 batches of 100, and measures each batch's sum after
        the run: its delay and the phase of the carrier that came back. A second, shorter run
        measures 1 000 replies one by one, to show what a single packet gives. The server runs
        each of the port's configurations (TX1 to RX1, TX2 to RX2, both at once); the charts
        below are TX1 to RX1's.
        """
    )
    return


@app.cell
def _(LO, RX_GAIN, TX_GAIN, band, radio, time):
    assert band                         # After the band's scan, which shares the radio.

    def _loopdelay(packets, batches):
        # The server's measurement through slot 1, bound for Linux while it runs,
        # with its finished data; the reply's test of TX1 to RX1 alone.
        radio.request("slot_linux", slot=1, port=6001)
        try:
            reply = radio.request("loopdelay", rx_gain_mdb=RX_GAIN * 1000, tx_gain_mdb=round(TX_GAIN * 1000),
                                  hz=int(LO), packets=packets, batches=batches, data=True)
        finally:
            radio.request("slot_off", slot=1)
        return reply, next(t for t in reply.results if t.config.startswith("TX1->RX1"))

    _started = time.monotonic()
    reply, test = _loopdelay(10_000, 100)            # 100 batches of 100 replies.
    _middle = time.monotonic()
    _single_reply, single = _loopdelay(1_000, 1_000)  # A batch a reply.
    _ended = time.monotonic()
    print(f"10 000 replies a configuration: {test.elapsed_ms / 1000:.1f} s for TX1 to RX1 "
          f"({test.per_second} a second), the request {_middle - _started:.1f} s")
    print(f"1 000 replies one by one: the request {_ended - _middle:.1f} s")
    return reply, single, test


@app.cell
def _(np, plt, test):
    _ch = test.channels[0]              # RX1.
    _reply = np.hypot(_ch.reply_re, _ch.reply_im)
    _mean = np.hypot(_ch.mean_re, _ch.mean_im)
    _lags = np.asarray(_ch.correlation_lags)

    _fig, _axes = plt.subplots(1, 2, figsize=(14, 4))
    _axes[0].plot(_reply, lw=0.6, alpha=0.6, label="one reply")
    _axes[0].plot(_mean, lw=1, label=f"{test.summed} averaged")
    _axes[0].set(xlabel="sample", ylabel="|x| (of full scale)", title="the received pulse")
    _axes[0].legend()
    _axes[1].plot(np.arange(_lags.size), _lags, "o-", lw=0.8, ms=3)
    _axes[1].axvline(_ch.delay_sets, color="tab:red", lw=0.8, ls=":")
    _axes[1].set(xlim=(_ch.delay_sets - 8, _ch.delay_sets + 8), xlabel="delay (samples)",
                 title="cross-correlation, averaged")
    for _ax in _axes:
        _ax.grid(alpha=0.3)
    _fig.tight_layout()
    _fig
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
        ## The noise, single packets against averages of 100

        Each chart puts the 1 000 single replies above the 100 averages of 100, on the same
        axis: the averages are about 10 times (√100) less spread. A deviation is shown as its
        time, in ns, or in ps when the largest is below 1 ns; each spread also as the distance
        light travels in it, in µm (1 ps is 300 µm). A phase is its share of a period (1 degree is 1.763 ps, or 529 µm, at
        1575.42 MHz), with the degrees on the chart's top.
        """
    )
    return


@app.cell
def _(np, plt):
    UM_PER_NS = 299_792.458             # The distance light travels in 1 ns, in µm.

    def in_time(*deviations_ns):
        # The deviations in ns while the largest is 1 ns or more, else in ps;
        # returns them, the unit and the unit's count a ns.
        largest = max(np.nanmax(np.abs(d)) for d in deviations_ns)
        per_ns, unit = (1.0, "ns") if largest >= 1 else (1000.0, "ps")
        return [d * per_ns for d in deviations_ns], unit, per_ns

    def spread(values, unit, per_ns):
        # A row's spread: in the axis's unit, and as light's travel in µm.
        sd = np.nanstd(values, ddof=1)
        return f"spread {sd:.3g} {unit} ({sd / per_ns * UM_PER_NS:,.0f} µm)"

    def spread_chart(rows, xlabel, title):
        # One histogram a row, (values, label, colour), on one shared axis,
        # each row's label in its corner.
        fig, axes = plt.subplots(len(rows), 1, figsize=(10, 2.6 * len(rows)), sharex=True, layout="constrained")
        edges = np.linspace(min(np.nanmin(v) for v, _, _ in rows), max(np.nanmax(v) for v, _, _ in rows), 61)
        for ax, (values, label, colour) in zip(axes, rows):
            ax.hist(values[~np.isnan(values)], bins=edges, color=colour)
            ax.text(0.01, 0.95, label, transform=ax.transAxes, va="top",
                    bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.8})
            ax.set(ylabel="batches")
            ax.grid(alpha=0.3)
        axes[-1].set_xlabel(xlabel)
        fig.suptitle(title)
        return fig, axes
    return UM_PER_NS, in_time, spread, spread_chart


@app.cell
def _(in_time, np, single, spread, spread_chart, test):
    def _delays_ns(t):
        # Each batch's delay around their mean, in ns.
        sets = np.asarray(t.channels[0].batch_delays_sets)
        return (sets - np.nanmean(sets)) / t.rate_hz * 1e9

    (_one, _hundred), _unit, _per_ns = in_time(_delays_ns(single), _delays_ns(test))
    _fig, _ = spread_chart(
        [(_one, f"single replies: {spread(_one, _unit, _per_ns)}", "tab:gray"),
         (_hundred, f"averages of 100: {spread(_hundred, _unit, _per_ns)}", "tab:blue")],
        f"deviation from the mean delay ({_unit})", "the delay TX1 to RX1")
    _fig
    return


@app.cell
def _(LO, UM_PER_NS, in_time, np, single, spread, spread_chart, test):
    def _phases_ns(t):
        # Each batch's carrier phase around their mean, as the time of that
        # share of a period, in ns.
        deg = np.degrees(np.unwrap(np.radians(np.asarray(t.channels[0].batch_phases_deg))))
        return (deg - np.nanmean(deg)) / 360 / LO * 1e9

    (_one, _hundred), _unit, _per_ns = in_time(_phases_ns(single), _phases_ns(test))
    _fig, _axes = spread_chart(
        [(_one, f"single replies: {spread(_one, _unit, _per_ns)}", "tab:gray"),
         (_hundred, f"averages of 100: {spread(_hundred, _unit, _per_ns)}", "tab:green")],
        f"phase deviation ({_unit})", f"the carrier's phase at {LO / 1e6:.2f} MHz")
    _per_deg = _per_ns / 360 / LO * 1e9   # The axis's unit a degree.
    _top = _axes[0].secondary_xaxis("top", functions=(lambda x: x / _per_deg, lambda deg: deg * _per_deg))
    _top.set_xlabel("degrees")
    _per_um = _per_ns / UM_PER_NS        # The axis's unit a µm of light's travel.
    _um = _axes[-1].secondary_xaxis(-0.45, functions=(lambda x: x / _per_um, lambda um: um * _per_um))
    _um.set_xlabel("phase deviation, as light's travel (µm)")
    _fig
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
        ## Every configuration

        The delay of all 10 000 replies summed, for each of the port's configurations, and how
        precisely it is known: its standard error, from the 100 batches.
        """
    )
    return


@app.cell
def _(reply):
    for _test in reply.results:
        for _ch in _test.channels:
            if not _ch.measured:
                print(f"{_test.config:>22}  RX{_ch.rx}: no pulse (is it cabled?)")
                continue
            print(f"{_test.config:>22}  RX{_ch.rx}: {_ch.delay_sets:.5f} samples ({_ch.delay_ns:.4f} ns) "
                  f"± {_ch.standard_error_ns * 1000:.2f} ps, {_test.summed} replies in "
                  f"{_test.elapsed_ms / 1000:.1f} s")
    return


if __name__ == "__main__":
    app.run()
