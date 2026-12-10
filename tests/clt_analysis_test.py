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

import json

import ansys.dpf.core as dpf
import pytest

from ansys.dpf.composites.clt_analysis import get_clt_input_from_sampling_point, get_clt_inputs
from ansys.dpf.composites.composite_model import CompositeModel
from ansys.dpf.composites.failure_criteria import CombinedFailureCriterion, MaxStressCriterion
from ansys.dpf.composites.sampling_point import _supports_multiple_sampling_points
from ansys.dpf.composites.server_helpers import version_older_than

from .helper import get_basic_shell_files
from .sampling_point_solid_stack_test import ELEMENT_OF_LAYERED_STACK
from .sampling_point_solid_stack_test import get_fc as get_solid_fc
from .sampling_point_solid_stack_test import get_file_paths as get_solid_file_paths


def test_get_clt_inputs(dpf_server):
    """CLT inputs evaluated in one batch match the ones of individual sampling points."""
    files = get_basic_shell_files(two_load_steps=True)
    composite_model = CompositeModel(files, server=dpf_server)
    cfc = CombinedFailureCriterion("max stress", [MaxStressCriterion()])
    element_ids = [3, 1, 4, 3]

    if not _supports_multiple_sampling_points(dpf_server):
        with pytest.raises(RuntimeError, match="several sampling points at once requires"):
            get_clt_inputs(composite_model, cfc, element_ids)
        return

    clt_inputs = get_clt_inputs(composite_model, cfc, element_ids, time=1.5)

    assert [clt_input["element_label"] for clt_input in clt_inputs] == element_ids
    assert clt_inputs[0] is not clt_inputs[3]
    for element_id, clt_input in zip(element_ids, clt_inputs):
        sampling_point = composite_model.get_sampling_point(cfc, element_id, time=1.5)
        converter = dpf.Operator(
            "composite::get_classical_laminate_theory_input_operator", server=dpf_server
        )
        converter.inputs.sampling_point_output(json.dumps(sampling_point.results))
        reference = json.loads(converter.outputs.classical_laminate_theory_input())
        assert clt_input == reference

    assert get_clt_inputs(composite_model, cfc, []) == []


def test_get_clt_input_from_sampling_point(dpf_server):
    """The CLT input of a sampling point matches the one of the batch evaluation."""
    files = get_basic_shell_files(two_load_steps=True)
    composite_model = CompositeModel(files, server=dpf_server)
    cfc = CombinedFailureCriterion("max stress", [MaxStressCriterion()])

    sampling_point = composite_model.get_sampling_point(cfc, 3, time=1.5)
    clt_input = get_clt_input_from_sampling_point(sampling_point, server=dpf_server)

    assert clt_input["element_label"] == 3
    if _supports_multiple_sampling_points(dpf_server):
        assert clt_input == get_clt_inputs(composite_model, cfc, [3], time=1.5)[0]


def test_get_clt_input_from_solid_sampling_point(dpf_server):
    """Solid sampling points are rejected because they have no laminate forces."""
    if version_older_than(dpf_server, "10.0"):
        pytest.skip("Sampling point for solids is supported since version 10.0 (2025 R2).")
    composite_model = CompositeModel(get_solid_file_paths(), server=dpf_server)
    sampling_point = composite_model.get_sampling_point(
        get_solid_fc(), ELEMENT_OF_LAYERED_STACK, time=1
    )

    with pytest.raises(ValueError, match="Only sampling points of shell elements"):
        get_clt_input_from_sampling_point(sampling_point, server=dpf_server)
