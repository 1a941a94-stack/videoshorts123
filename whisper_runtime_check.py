"""Verify the local Whisper runtime without contacting content platforms."""
import argparse
import json
import math
import os
import struct
import tempfile
import wave
from pathlib import Path


def check_runtime(load_model=False):
    import av
    import ctranslate2
    import faster_whisper
    from faster_whisper.audio import decode_audio

    # Exercise PyAV through the actual Faster Whisper decoding path.
    # This detects incompatible PyAV releases without downloading model weights.
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / 'fixture.wav'
        sample_rate = 16000
        with wave.open(str(source), 'wb') as stream:
            stream.setnchannels(1)
            stream.setsampwidth(2)
            stream.setframerate(sample_rate)
            stream.writeframes(b''.join(
                struct.pack('<h', round(1000 * math.sin(2 * math.pi * 440 * n / sample_rate)))
                for n in range(sample_rate)
            ))
        audio = decode_audio(str(source), sampling_rate=sample_rate)
        if len(audio) != sample_rate:
            raise RuntimeError('Unexpected decoded audio length')
        cpu_types = sorted(ctranslate2.get_supported_compute_types('cpu'))
        device = os.getenv('CLIP_DEVICE', 'cpu')
        compute = os.getenv('CLIP_COMPUTE', 'int8' if device == 'cpu' else 'float16')
        if device == 'cpu' and compute != 'auto' and compute != 'default' and compute not in cpu_types:
            raise RuntimeError(f'Unsupported CPU compute type: {compute}')
        result = {
            'ok': True,
            'faster_whisper': getattr(faster_whisper, '__version__', 'unknown'),
            'pyav': av.__version__,
            'ctranslate2': ctranslate2.__version__,
            'cpu_compute_types': cpu_types,
            'device': device,
            'compute': compute,
            'decoded_samples': len(audio),
            'model_loaded': False,
        }
        if load_model:
            from captions import model
            segments, _ = model().transcribe(str(source), vad_filter=False, language='en')
            # Force lazy execution. This fixture is a tone, not speech, so no
            # assertion is made about recognized words.
            list(segments)
            result['model_loaded'] = True
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--load-model', action='store_true')
    args = parser.parse_args()
    print(json.dumps(check_runtime(args.load_model), indent=2))
