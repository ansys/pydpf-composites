# Copyright (C) 2022 - 2026 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
# SPDX-License-Identifier: MIT
#
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

import warnings

import pytest

from ansys.dpf.composites._composite_model_impl_helpers import (
    _deprecated_composite_definition_label,
)


class _Dummy:
    @_deprecated_composite_definition_label
    def method(self, element_id: int, composite_definition_label: str | None = None) -> int:
        return element_id


@pytest.mark.parametrize(
    "call",
    [
        lambda obj: obj.method(1, "label"),
        lambda obj: obj.method(1, composite_definition_label="label"),
    ],
    ids=["positional", "keyword"],
)
def test_deprecated_composite_definition_label_warns(call):
    with pytest.warns(DeprecationWarning, match="composite_definition_label is deprecated"):
        assert call(_Dummy()) == 1


@pytest.mark.parametrize("label", [None, ""])
def test_deprecated_composite_definition_label_no_warning_without_label(label):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert _Dummy().method(1, label) == 1
        assert _Dummy().method(1) == 1
