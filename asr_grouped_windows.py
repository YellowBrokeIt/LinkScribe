"""Experimental: retain neighboring speech context within one native window."""


def coalesce_windows(spans, *, max_samples):
    """Merge adjacent admitted spans without creating a new cut or dropping PCM.

    Return None on fallback. Only original, silence-proven boundaries survive.
    The cap is the model's existing 30-second physical context, not a new
    decoding setting. No audio or text is changed.
    """
    if spans is None:
        return None
    if max_samples <= 0:
        raise ValueError('Invalid native window cap')
    out = []
    for start, end in spans:
        if start != (out[-1][1] if out else 0) or not 0 < end-start <= max_samples:
            raise ValueError('Invalid admitted window geometry')
        if out and end-out[-1][0] <= max_samples:
            out[-1] = (out[-1][0], end)
        else:
            out.append((start, end))
    return out if len(out) >= 2 else None
