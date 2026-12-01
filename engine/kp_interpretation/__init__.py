"""KP interpretation, work package WP-K1 stage S1 (ADR-0139, ACCEPTED as amended), isolated from the Parashari path.

- conditions.py   closed evaluation of `cusp_sublord_signifies` on the 7th cusp and one of its two certified groups only,
                  answered from KP_SIGNIFICATOR_V1 on a KP chart computed under KP_KRISHNAMURTI (ADR-0139 s9.3);
- application.py  every variant of one KP fixture rule version applied to one synthetic KP chart, recomputed from its
                  recorded origin by the KP kernel, with a content hash on every record and verification against the chart.

This package imports nothing from engine.parashari, engine.interpretation or engine.projection.natal, and they import
nothing from it (ADR-0139 s9.4 K7). It applies only the synthetic KP fixture rules of the KP fixture publication: no
genuine KP rule is applied in stage S1. Nothing here persists anything, predicts, scores or computes confidence.
"""
