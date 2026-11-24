from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

SCRIPT_DIR = Path(__file__).parent

def main():
    create_half_band_taps_and_response()
    create_two_tap_average_vs_half_band()

def design_half_band(num_taps):
    """
    Designs a windowed-sinc half-band filter. Length must be 4K+3 so the outermost taps are non-zero.
    Returns (n, h), where n is the tap index relative to the centre tap.
    """
    n = np.arange(num_taps) - (num_taps - 1) // 2
    h = 0.5 * np.sinc(n / 2) * np.hamming(num_taps)
    h[n % 2 == 0] = 0.0  # Clean up floating point noise, these are exactly zero in theory
    # Normalise to unity gain at DC. Only the odd taps are scaled, as the centre tap must stay at
    # exactly 0.5 to keep the half-band symmetry.
    odd = n % 2 != 0
    h[odd] = h[odd] * 0.5 / np.sum(h[odd])
    h[n == 0] = 0.5
    return n, h

def create_half_band_taps_and_response():
    num_taps = 19
    n, h = design_half_band(num_taps)

    # Zero-phase amplitude response A(f) = h[0] + 2 * sum(h[n] * cos(2*pi*f*n)), for n > 0
    f = np.linspace(0, 0.5, 1000)  # Normalised frequency [f/fs]
    amplitude = np.array([np.sum(h * np.cos(2 * np.pi * fi * n)) for fi in f])

    fig, axes = plt.subplots(ncols=1, nrows=2, figsize=(8, 8))

    # Taps
    ax = axes[0]
    is_zero = (n % 2 == 0) & (n != 0)
    markerline, stemlines, baseline = ax.stem(n[~is_zero], h[~is_zero], label='Non-zero taps')
    plt.setp(baseline, color='black', linewidth=1)
    ax.plot(n[is_zero], h[is_zero], 'o', color='C3', label='Zero taps')
    ax.set_xticks(n)
    ax.set_xlabel('Tap index relative to centre, $n$')
    ax.set_ylabel('Coefficient, $h[n]$')
    ax.set_title(f'{num_taps}-tap half-band filter coefficients')
    ax.grid(alpha=0.4)
    ax.legend()

    # Amplitude response
    ax = axes[1]
    ax.plot(f, amplitude, label='Amplitude response $A(f)$')
    ax.plot(f, 1 - amplitude[::-1], '--', color='C1', label='$1 - A(f_s/2 - f)$ (rotated by 180°)')
    ax.plot(0.25, 0.5, 'o', color='C3', label='$(f_s/4,\\ 0.5)$')
    ax.axvline(0.25, color='gray', linestyle=':', linewidth=1)
    ax.axhline(0.5, color='gray', linestyle=':', linewidth=1)
    ax.set_xlim(0, 0.5)
    ax.set_xticks([0, 0.125, 0.25, 0.375, 0.5])
    ax.set_xticklabels(['0', '$f_s/8$', '$f_s/4$', '$3f_s/8$', '$f_s/2$'])
    ax.set_xlabel('Frequency')
    ax.set_ylabel('Amplitude (linear)')
    ax.set_title('Amplitude response')
    ax.grid(alpha=0.4)
    ax.legend()

    fig.tight_layout()
    plt.savefig(SCRIPT_DIR / 'half-band-filter-taps-and-amplitude-response.png')

def create_two_tap_average_vs_half_band():
    f = np.linspace(0, 0.5, 1000)  # Normalised frequency [f/fs]

    # 2-tap average [0.5, 0.5]. |H(f)| = |cos(pi*f)|
    two_tap_mag = np.abs(np.cos(np.pi * f))

    n, h = design_half_band(19)
    half_band_mag = np.abs(np.array([np.sum(h * np.cos(2 * np.pi * fi * n)) for fi in f]))

    def to_db(mag):
        return 20 * np.log10(np.maximum(mag, 1e-6))

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(f, to_db(two_tap_mag), label='2-tap average')
    ax.plot(f, to_db(half_band_mag), label='19-tap half-band')
    ax.axvline(0.25, color='gray', linestyle=':', linewidth=1, label='$f_s/4$ (new Nyquist frequency)')
    ax.set_xlim(0, 0.5)
    ax.set_ylim(-80, 5)
    ax.set_xticks([0, 0.125, 0.25, 0.375, 0.5])
    ax.set_xticklabels(['0', '$f_s/8$', '$f_s/4$', '$3f_s/8$', '$f_s/2$'])
    ax.set_xlabel('Frequency')
    ax.set_ylabel('Gain [dB]')
    ax.set_title('2-tap average vs. 19-tap half-band filter')
    ax.grid(alpha=0.4)
    ax.legend(loc='lower left')

    fig.tight_layout()
    plt.savefig(SCRIPT_DIR / 'two-tap-average-vs-half-band-filter-response.png')

if __name__ == '__main__':
    main()
