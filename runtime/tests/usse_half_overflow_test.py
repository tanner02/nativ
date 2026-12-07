#!/usr/bin/env python3
"""USSE half conversion truncates finite overflow without losing explicit specials."""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
code = r'''
#include "usse.c"
#include <assert.h>
#include <float.h>
#include <math.h>
uint8_t *recomp_mem;

static uint32_t half(float value) { return usse_float_to_lane(value, TY_F16); }
int main(void) {
    /* The WRC4 material reciprocal exceeds half's range; RTZ retains max finite. */
    const float overflow[] = {65520.0f, 65536.0f, 100000.0f, FLT_MAX};
    for (unsigned i = 0; i < sizeof overflow / sizeof overflow[0]; i++) {
        assert(half(overflow[i]) == 0x7bff);
        assert(half(-overflow[i]) == 0xfbff);
    }
    assert(half(65504.0f) == 0x7bff);
    assert(half(-65504.0f) == 0xfbff);
    /* True infinities and NaNs remain specials rather than finite colours. */
    assert(half(INFINITY) == 0x7c00);
    assert(half(-INFINITY) == 0xfc00);
    uint32_t nan = half(NAN);
    assert((nan & 0x7c00) == 0x7c00 && (nan & 0x03ff) != 0);
    /* Ordinary values still truncate; signs and subnormals are preserved. */
    assert(half(0.0f) == 0);
    assert(half(-0.0f) == 0x8000);
    assert(half(1.0f) == 0x3c00);
    assert(half(-2.0f) == 0xc000);
    assert(half(1.0009765625f) == 0x3c01);
    assert(half(1.00075f) == 0x3c00);
    assert(half(-1.00075f) == 0xbc00);
    assert(half(0x1p-24f) == 1);
    assert(half(-0x1p-24f) == 0x8001);
    return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='nativ-half-overflow-') as tmp:
    directory = Path(tmp)
    source, binary = directory / 'test.c', directory / 'test'
    source.write_text(code)
    includes = [root / 'runtime' / p for p in ('gfx', 'core', 'platform')] + [root / 'recompiler', root]
    command = [os.environ.get('CC', 'clang'), '-O2'] + [a for p in includes for a in ('-I', str(p))]
    subprocess.run(command + [str(source), '-lm', '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True, timeout=10)
print('USSE half conversion: signed finite overflow, explicit specials and RTZ values passed')
