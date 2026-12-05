#!/usr/bin/env python3
"""Check that bounded diagnostic WAV captures keep a valid, exact-length header."""
from pathlib import Path
import os
import subprocess
import tempfile
import wave

root = Path(__file__).resolve().parents[2]
text = (root / 'runtime/gfx/display.c').read_text()
source = text[text.index('static FILE *wav_f[8]'):text.index('/* (port, SCE_AUDIO_VOLUME_FLAG_L_CH')]
prefix = '''#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static uint32_t port_len[8], port_ch[8], port_freq[8];
'''
suffix = '''
int main(int argc, char **argv) {
 static int16_t pcm[2048];
 for (int i=0;i<2048;i++) pcm[i]=123;
 port_len[0]=256;port_ch[0]=2;port_freq[0]=(uint32_t)atoi(argv[1]);
 for (int i=0;i<400;i++) wav_write(0,pcm);
 fclose(wav_f[0]);
 return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='nativ-capture-test-') as name:
    temp = Path(name)
    c = temp / 'test.c'
    exe = temp / 'test'
    c.write_text(prefix + source + suffix)
    subprocess.run([os.environ.get('CC', 'clang'), '-O1', str(c), '-o', str(exe)], check=True)
    for rate, limit, frames in [(48000, '1', 48000), (44100, '1', 44100), (48000, '0', 400 * 256)]:
        env = {k: v for k, v in os.environ.items() if not k.startswith('RECOMP_')}
        env.update(RECOMP_AUDIO_WAV_DIR=str(temp), RECOMP_AUDIO_WAV_SECONDS=limit)
        subprocess.run([str(exe), str(rate)], env=env, check=True, timeout=10)
        path = temp / f'port0_{rate}Hz_2ch.wav'
        with wave.open(str(path), 'rb') as wav:
            assert wav.getframerate() == rate and wav.getnchannels() == 2
            assert wav.getnframes() == frames
            assert len(wav.readframes(frames + 1)) == frames * 4
        assert path.stat().st_size == 44 + frames * 4
print('WAV capture: exact 48 kHz/44.1 kHz limits and unlimited recording passed')
