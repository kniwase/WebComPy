---
title: Inputs & Controls
description: Live showcase of 24 webcompy.ui inputs: text, sliders, selection, date/time, file, code, and staged ParameterForm.
---

# Inputs & Controls

The input and parameter controls from `webcompy.ui` cover everyday text entry, numeric and slider editing, searchable selection, date and time picking, file selection, code editing, and staged parameter forms. Every control below is imported from `webcompy.ui` and rendered live; matching headless variants with the same behavior live under `webcompy.ui.headless`.

## Component overview

| Component | Purpose | Key props |
|---|---|---|
| `FormField` | Pairs a label, control, and error region | `field`, `label`, default slot |
| `Input` | Single-line text input | `value` or `field`, `placeholder`, `disabled`, `required` |
| `Textarea` | Multi-line text input | `value` or `field`, `rows`, `placeholder` |
| `Select` | Native dropdown built from options | `options` (`value`/`label`), `value` or `field` |
| `Checkbox` | Boolean checkbox | `value` or `field` (label via `FormField`) |
| `Switch` | Toggle switch (`role="switch"`) | `value` or `field`, `label` |
| `RadioGroup` | Fieldset radio group with legend | `options`, `legend`, `value` or `field` |
| `Radio` | Single radio for custom group compositions | `option_value`, `value`, `name` |
| `FileDropzone` | Drag-and-drop and click file surface | `accept`, `hint`, `clearable`, `value` (`list[LocalFile]`) |
| `NumberInput` | Numeric input with steppers | `min`, `max`, `step`, `value` or `field` |
| `Slider` | Single-value slider with marks | `min`, `max`, `step`, `marks`, `format_value` |
| `RangeSlider` | Dual-thumb low/high slider | `value` (`(low, high)`), `min`, `max`, `step` |
| `SelectSlider` | Slider over discrete string options | `options` (strings), `value` |
| `Combobox` | Searchable single or multi selection | `options`, `multiple`, `placeholder`, `empty_text` |
| `Pills` | Pill group, single or multi selection | `options`, `selection_mode`, `clearable` |
| `SegmentedControl` | Segmented radiogroup selector | `options`, `value` or `field` |
| `ColorInput` | Color picker synced with a hex text field | `value` or `field` |
| `DateInput` | ISO date input | `value`, `min`, `max` |
| `TimeInput` | ISO local time input | `value`, `min`, `max`, `step` |
| `DateTimeInput` | ISO local datetime input | `value`, `min`, `max`, `step` |
| `DateRangeInput` | Start/end date pair | `value` (`(start, end)`), `min`, `max` |
| `FileInput` | Compact file picker button | `accept`, `multiple`, `clearable`, `value` (`list[LocalFile]`) |
| `CodeInput` | Monospace code editor | `value`, `language`, `line_numbers`, `readonly` |
| `ParameterForm` | Staged drafts committed with Apply/Reset | `fields`, `builder` (`controller.drafts`), `controller.dirty` |

## Live example

Interact with the live controls below: type, slide, search, pick dates and files, edit code, then stage `ParameterForm` edits and commit them with Apply.

## Notes & caveats

- Bind each control with either `field=` or `value=` (plus `on_change=` for plain callbacks), not both; `FormField` error messages appear only after the field is touched (for example on blur), so clear the username demo and blur to reveal its error.
- When `FormField` provides the label, do not repeat a `label=` on the inner `Checkbox`; likewise `RadioGroup` renders its own `legend=`.
- File controls bind a `Signal[list[LocalFile]]`: `accept` filters the picker, and multiple files are kept only with `multiple=True`.
- Date, time, and datetime values are ISO strings, and `DateRangeInput` holds a `(start, end)` pair whose endpoints may be empty.
- `ParameterForm` edits write to staged `controller.drafts` only: committed values (and the JSON readout) change on Apply, while Reset restores the drafts; `controller.dirty` reports pending changes.

## Next steps

- See collapsible panels and status indicators in [Disclosure & Feedback](/documents/ui/disclosure).
- Explore menus and navigation patterns in [Navigation](/documents/ui/navigation).
- Learn validated field binding in depth in [Forms](/documents/basic/forms).
- Review custom styling and ARIA contracts in the [UI Headless Contract](/documents/advanced/ui-headless-contract).
- Full API: [UI & Theme API](/documents/api/ui).
