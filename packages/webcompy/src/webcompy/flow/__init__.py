"""Imperative UI builder compiling builder functions into standard components.

A builder function receives a ``FlowUI`` facade and emits content through
facade calls in top-to-bottom order. ``define_flow_component`` compiles the
builder into a standard component generator, so flow components compose with
routing, declarative elements, and reactive views like any other component.
"""

from __future__ import annotations

from webcompy.flow._flow import FlowUI, define_flow_component

__all__ = ["FlowUI", "define_flow_component"]
