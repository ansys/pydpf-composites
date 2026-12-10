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

"""Functions for the classical laminate theory (CLT) analysis."""
from collections.abc import Sequence
import copy
import json
from typing import Any, cast

from ansys.dpf.core.server_types import BaseServer

from ansys.dpf import core as dpf

from .composite_model import CompositeModel
from .failure_criteria import CombinedFailureCriterion
from .sampling_point import (
    _MULTIPLE_SAMPLING_POINTS_NOT_SUPPORTED,
    _SAMPLING_POINTS_OUTPUT_PIN,
    _get_sampling_point_evaluator,
    _supports_multiple_sampling_points,
)
from .sampling_point_types import SamplingPoint

__all__ = ("get_clt_inputs", "get_clt_input_from_sampling_point")


def get_clt_inputs(
    composite_model: CompositeModel,
    combined_criterion: CombinedFailureCriterion,
    element_ids: Sequence[int],
    time: float | None = None,
) -> list[dict[str, Any]]:
    """Get the classical laminate theory (CLT) inputs of several shell elements.

    A CLT input holds the lay-up, the materials and the laminate forces of an
    element. It is the input of the ``composite::classical_laminate_theory_operator``.
    The sampling points of all elements are evaluated and converted on the server in
    a single call, so this function is much faster than creating the sampling points
    with :meth:`.CompositeModel.get_sampling_point` and converting them one by one.

    This function requires a DPF server that supports the evaluation of several
    sampling points at once (Ansys 2027 R2 or later), and MAPDL results of layered
    shell elements. For large models, call it for chunks of elements to limit the
    memory usage. To convert an existing sampling point, use
    :func:`get_clt_input_from_sampling_point`.

    Parameters
    ----------
    composite_model:
        Composite model with the results.
    combined_criterion:
        Combined failure criterion used to evaluate the sampling points.
    element_ids:
        Element IDs or labels of layered shell elements.
    time:
        Time or frequency at which to evaluate the sampling points. If ``None``,
        the last time or frequency in the result file is used.

    Returns
    -------
    :
        CLT inputs (parsed JSON objects) in the order of ``element_ids``.
    """
    meshed_region = composite_model.get_mesh()
    # pylint: disable=protected-access
    if not _supports_multiple_sampling_points(meshed_region._server):
        raise RuntimeError(_MULTIPLE_SAMPLING_POINTS_NOT_SUPPORTED)
    if not element_ids:
        return []

    unique_element_ids = list(dict.fromkeys(int(element_id) for element_id in element_ids))
    scope = dpf.Scoping(location=dpf.locations.elemental)
    scope.ids = unique_element_ids
    sampling_point_evaluator = _get_sampling_point_evaluator(
        element_scope=scope,
        combined_criterion=combined_criterion,
        time=time,
        material_operators=composite_model.material_operators,
        meshed_region=meshed_region,
        layup_provider=composite_model.get_layup_operator(),
        rst_streams_provider=composite_model.get_rst_streams_provider(),
        unit_system=composite_model.unit_system,
    )
    # The sampling points are converted on the server without converting them to JSON first.
    clt_input_converter = dpf.Operator("composite::get_classical_laminate_theory_input_operator")
    clt_input_converter.connect(0, sampling_point_evaluator, _SAMPLING_POINTS_OUTPUT_PIN)
    clt_inputs = cast(
        list[dict[str, Any]],
        json.loads(clt_input_converter.get_output(pin=0, output_type=dpf.types.string)),
    )

    clt_inputs_by_element_id = {
        int(clt_input["element_label"]): clt_input for clt_input in clt_inputs
    }
    missing = [
        element_id
        for element_id in unique_element_ids
        if element_id not in clt_inputs_by_element_id
    ]
    if missing:
        raise RuntimeError(f"The CLT inputs of the elements {missing} are missing.")
    result = []
    returned: set[int] = set()
    for element_id in element_ids:
        clt_input = clt_inputs_by_element_id[int(element_id)]
        # Duplicated element IDs get independent copies.
        result.append(copy.deepcopy(clt_input) if int(element_id) in returned else clt_input)
        returned.add(int(element_id))
    return result


def get_clt_input_from_sampling_point(
    sampling_point: SamplingPoint, server: BaseServer | None = None
) -> dict[str, Any]:
    """Get the classical laminate theory (CLT) input of a sampling point.

    The CLT input is computed from the results of the sampling point, so the sampling
    point is not evaluated again if its results are up to date. Each call runs one
    operator on the server. To get the CLT inputs of many elements, use
    :func:`get_clt_inputs`, which evaluates and converts them in a single call.

    Parameters
    ----------
    sampling_point:
        Sampling point of a layered shell element.
    server:
        DPF server on which the conversion runs. If ``None``, the global server is used.

    Returns
    -------
    :
        CLT input (parsed JSON object).
    """
    results = sampling_point.results
    if not isinstance(results, list) or len(results) != 1:
        raise ValueError("The results of the sampling point must contain exactly one entry.")
    # Solid sampling points have no laminate forces, so their CLT input would be incomplete.
    element_type = results[0].get("element_type", "shell")
    if element_type != "shell":
        raise ValueError(
            f"Only sampling points of shell elements are supported. The sampling point "
            f"{sampling_point.name} is of type {element_type}."
        )

    clt_input_converter = dpf.Operator(
        "composite::get_classical_laminate_theory_input_operator", server=server
    )
    clt_input_converter.connect(0, json.dumps(results))
    return cast(
        dict[str, Any],
        json.loads(clt_input_converter.get_output(pin=0, output_type=dpf.types.string)),
    )
