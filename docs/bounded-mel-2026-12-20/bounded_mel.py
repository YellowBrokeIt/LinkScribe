"""Experimental blockwise Faster Whisper frontend; not enabled in the app."""
import numpy as np


def bounded_mel(extractor, waveform, padding=160, *, block_frames=4096):
    """Keep the original frame grid and global log-Mel normalization.

    This candidate supports the existing 400/160 frontend only. It delegates
    the FFT to the supplied extractor and never splits recognition itself.
    """
    if (waveform.ndim != 1 or waveform.dtype != np.float32 or
            extractor.n_fft != 400 or extractor.hop_length != 160 or
            type(padding) is not int or padding < 0 or
            type(block_frames) is not int or not 1 <= block_frames <= 8192):
        raise ValueError('Unsupported bounded frontend configuration')
    fft, hop = extractor.n_fft, extractor.hop_length
    half = fft // 2
    total = waveform.size + padding
    if total <= half or total // hop == 0:
        return extractor(waveform, padding=padding)
    frames = total // hop  # native centered STFT discards its last frame
    result = np.empty((extractor.mel_filters.shape[0], frames), dtype=np.float32)
    window = np.hanning(fft + 1)[:-1].astype(np.float32)
    for first in range(0, frames, block_frames):
        stop = min(first + block_frames, frames)
        left = first * hop - half
        right = (stop - 1) * hop - half + fft
        if 0 <= left and right <= waveform.size:
            block = waveform[left:right]
        else:
            # Reflect at the ends of the zero-padded input, not at each block.
            indices = np.arange(left, right, dtype=np.int64)
            indices = np.where(indices < 0, -indices, indices)
            indices = np.where(indices >= total, 2 * total - 2 - indices, indices)
            block = np.zeros(indices.size, dtype=np.float32)
            real = indices < waveform.size
            block[real] = waveform[indices[real]]
        spectrum = extractor.stft(block, fft, hop, window=window,
                                  center=False, return_complex=True).astype(np.complex64)
        magnitude = np.abs(spectrum) ** 2
        mel = extractor.mel_filters @ magnitude
        result[:, first:stop] = np.log10(np.clip(mel, a_min=1e-10, a_max=None))
    # The dynamic-range floor must be based on the entire recording.
    np.maximum(result, result.max() - 8.0, out=result)
    result += 4.0
    result /= 4.0
    return result
