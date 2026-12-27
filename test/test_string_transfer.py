#!/usr/bin/env python3
#
# Copyright (c) Bo Peng and the University of Texas MD Anderson Cancer Center
# Distributed under the terms of the 3-clause BSD License.
"""Data transferred between SoS and Bash must not be run as code.

These tests run the generated statements with bash, without a notebook.
"""
import asyncio
import shutil
import subprocess

import pytest
from sos.utils import env

from sos_bash.kernel import sos_Bash

pytestmark = pytest.mark.skipif(
    not shutil.which('bash'), reason='Bash is not available')

# the payloads try to create a file called "marker"
STRINGS = [
    '',
    'plain',
    'a\'b"c',
    'O\'Brien $(touch marker) `touch marker`',
    '#{`touch marker`}} %(x)',
    ')\n`touch marker`\n%(',
    '$(run(`touch marker`)) """ $x',
    'x\\\'; system("touch marker"); %',
    'x\'; touch marker; \'',
    'x" + str(open("marker", "w")) + r"',
    'x""" + str(open("marker", "w")) + r"""',
    'line1\nline2\r\n\tend',
    'back\\slash\\n\\',
    '\x03\x04\x15touch marker\n\x1b["',
    'é中😀',
    'long \'"\\$# ' * 60,
]


@pytest.fixture(autouse=True)
def no_marker(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    yield
    assert not (tmp_path / 'marker').exists(), 'data was run as code'


class Kernel:
    """The part of the SoS kernel used by the language module"""

    def __init__(self):
        self.statements = []

    async def run_cell(self, code, *args, **kwargs):
        self.statements.append(code)

    def warn(self, message):
        if str(message).startswith('Failed'):
            raise AssertionError(message)


def transfer_from_sos(value):
    kernel = Kernel()
    env.sos_dict.set('var', value)
    asyncio.run(sos_Bash(kernel).get_vars(['var']))
    return kernel


@pytest.mark.parametrize('value', STRINGS)
def test_string_from_sos(value):
    statement = transfer_from_sos(value).statements[0]
    # the terminal of the Bash kernel would act on these characters
    assert not any(ord(x) < 32 or ord(x) == 127 for x in statement)
    output = subprocess.run(['bash', '-c', statement + '; printf %s "$var"'],
                            capture_output=True, check=True).stdout
    assert output.decode() == value
