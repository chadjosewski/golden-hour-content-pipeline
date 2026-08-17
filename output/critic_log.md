# Evaluator Log (GER loop)

Per item: the generator's draft, then EVERY evaluator round — what was judged, the violations flagged, and the refiner's correction that the next round re-checked. The convergence path is the point: a correction is only allowed to ship after an evaluator pass approved it. Items that never converged are in the Escalations section at the bottom and are absent from the content files.

> **15 item(s):** 9 clean on the first evaluation, 4 converged after refinement, **2 ESCALATED** (withheld from the content files — see the Escalations section).

## Pain / plea barks (`pain_barks`)

### external hemorrhage / severe / conscious / fearful

**Outcome:** converged after 1 refine round (2 evaluation(s), 1 refine round(s))

**Generator draft:**

```json
{
  "injury_type": "external hemorrhage",
  "severity": "severe",
  "consciousness": "conscious",
  "respiratory_status": "normal",
  "affect": "fearful",
  "is_intelligible_speech": true,
  "vocalization": "I'm bleeding—please, I'm bleeding so much!",
  "trigger": "Pain spike from severe uncontrolled hemorrhage crosses threshold while casualty remains conscious",
  "physiology_trace": "hemorrhage"
}
```

**Round 1** — judged the generator draft: **FAIL**, 1 violation(s)

- R5. PHYSIOLOGY-TRACEABILITY: physiology_trace is 'hemorrhage' which is not a named physiology variable according to the retrieved context. The GDD chunks list specific variables: 'heart rate, pressures, SpO2, respiration rate, level of consciousness, hemorrhage, injuries, arrest' and 'hemorrhage rate'. The trace should be 'hemorrhage rate' (the measurable physiological variable) not 'hemorrhage' (the injury category).

Refiner correction proposed in round 1 (re-checked in round 2 if the budget allowed):

```json
{
  "injury_type": "external hemorrhage",
  "severity": "severe",
  "consciousness": "conscious",
  "respiratory_status": "normal",
  "affect": "fearful",
  "is_intelligible_speech": true,
  "vocalization": "I'm bleeding—please, I'm bleeding so much!",
  "trigger": "Pain spike from severe uncontrolled hemorrhage crosses threshold while casualty remains conscious",
  "physiology_trace": "hemorrhage rate"
}
```

**Round 2** — judged the refiner correction from round 1: **PASS (clean)**, 0 violation(s)

**Shipped (evaluator-approved):**

```json
{
  "injury_type": "external hemorrhage",
  "severity": "severe",
  "consciousness": "conscious",
  "respiratory_status": "normal",
  "affect": "fearful",
  "is_intelligible_speech": true,
  "vocalization": "I'm bleeding—please, I'm bleeding so much!",
  "trigger": "Pain spike from severe uncontrolled hemorrhage crosses threshold while casualty remains conscious",
  "physiology_trace": "hemorrhage rate"
}
```

### tension pneumothorax / critical / conscious / respiratory distress

**Outcome:** clean on first evaluation (1 evaluation(s), 0 refine round(s))

**Generator draft:**

```json
{
  "injury_type": "tension pneumothorax",
  "severity": "critical",
  "consciousness": "conscious",
  "respiratory_status": "distress",
  "affect": "panicked",
  "is_intelligible_speech": true,
  "vocalization": "I can't— can't breathe— help me—!",
  "trigger": "Repeating pain/plea bark during active tension pneumothorax with critical severity and respiratory distress, before needle decompression intervention",
  "physiology_trace": "Respiration rate, SpO2, and cardiac output (tension pneumothorax compresses venous return and impairs gas exchange)"
}
```

**Round 1** — judged the generator draft: **PASS (clean)**, 0 violation(s)

**Shipped (evaluator-approved):**

```json
{
  "injury_type": "tension pneumothorax",
  "severity": "critical",
  "consciousness": "conscious",
  "respiratory_status": "distress",
  "affect": "panicked",
  "is_intelligible_speech": true,
  "vocalization": "I can't— can't breathe— help me—!",
  "trigger": "Repeating pain/plea bark during active tension pneumothorax with critical severity and respiratory distress, before needle decompression intervention",
  "physiology_trace": "Respiration rate, SpO2, and cardiac output (tension pneumothorax compresses venous return and impairs gas exchange)"
}
```

### airway obstruction / severe / conscious / obstructed

**Outcome:** clean on first evaluation (1 evaluation(s), 0 refine round(s))

**Generator draft:**

```json
{
  "injury_type": "airway obstruction",
  "severity": "severe",
  "consciousness": "conscious",
  "respiratory_status": "obstructed",
  "affect": "distressed",
  "is_intelligible_speech": false,
  "vocalization": "[high-pitched inspiratory stridor with panicked attempts to force air through]",
  "trigger": "Repeating bark during severe airway obstruction before any airway intervention; fires when consciousness remains intact but airway patency is critically compromised",
  "physiology_trace": "Airway resistance / SpO2 / Respiration rate"
}
```

**Round 1** — judged the generator draft: **PASS (clean)**, 0 violation(s)

**Shipped (evaluator-approved):**

```json
{
  "injury_type": "airway obstruction",
  "severity": "severe",
  "consciousness": "conscious",
  "respiratory_status": "obstructed",
  "affect": "distressed",
  "is_intelligible_speech": false,
  "vocalization": "[high-pitched inspiratory stridor with panicked attempts to force air through]",
  "trigger": "Repeating bark during severe airway obstruction before any airway intervention; fires when consciousness remains intact but airway patency is critically compromised",
  "physiology_trace": "Airway resistance / SpO2 / Respiration rate"
}
```

### external hemorrhage / critical / UNCONSCIOUS

**Outcome:** clean on first evaluation (1 evaluation(s), 0 refine round(s))

**Generator draft:**

```json
{
  "injury_type": "external hemorrhage",
  "severity": "critical",
  "consciousness": "unconscious",
  "respiratory_status": "normal",
  "affect": "unresponsive",
  "is_intelligible_speech": false,
  "vocalization": "[silence — no vocalization]",
  "trigger": "Level of consciousness below unconsciousness threshold; hard-override rule forces Unconscious output state",
  "physiology_trace": "level of consciousness (Stage 1 ground-truth input); Hard-override rule (Stage 7): level of consciousness below unconsciousness threshold suppresses vocalization entirely, bypassing appraisal/coping path"
}
```

**Round 1** — judged the generator draft: **PASS (clean)**, 0 violation(s)

**Shipped (evaluator-approved):**

```json
{
  "injury_type": "external hemorrhage",
  "severity": "critical",
  "consciousness": "unconscious",
  "respiratory_status": "normal",
  "affect": "unresponsive",
  "is_intelligible_speech": false,
  "vocalization": "[silence — no vocalization]",
  "trigger": "Level of consciousness below unconsciousness threshold; hard-override rule forces Unconscious output state",
  "physiology_trace": "level of consciousness (Stage 1 ground-truth input); Hard-override rule (Stage 7): level of consciousness below unconsciousness threshold suppresses vocalization entirely, bypassing appraisal/coping path"
}
```

### minor injury / minor / conscious / stoic (Green)

**Outcome:** clean on first evaluation (1 evaluation(s), 0 refine round(s))

**Generator draft:**

```json
{
  "injury_type": "minor injury",
  "severity": "minor",
  "consciousness": "conscious",
  "respiratory_status": "normal",
  "affect": "stoic",
  "is_intelligible_speech": true,
  "vocalization": "I'm fine. Help the others first.",
  "trigger": "Ambient vocalization during Untriaged or Sorted states; may also fire when trainee approaches for assessment",
  "physiology_trace": "pain_lingering (low baseline from minor injury severity; stoic appraisal suppresses acute pain expression per Stage 4→6 coping policy)"
}
```

**Round 1** — judged the generator draft: **PASS (clean)**, 0 violation(s)

**Shipped (evaluator-approved):**

```json
{
  "injury_type": "minor injury",
  "severity": "minor",
  "consciousness": "conscious",
  "respiratory_status": "normal",
  "affect": "stoic",
  "is_intelligible_speech": true,
  "vocalization": "I'm fine. Help the others first.",
  "trigger": "Ambient vocalization during Untriaged or Sorted states; may also fire when trainee approaches for assessment",
  "physiology_trace": "pain_lingering (low baseline from minor injury severity; stoic appraisal suppresses acute pain expression per Stage 4→6 coping policy)"
}
```

## Command-response lines (`command_responses`)

### "walk to me" / minor injury / conscious / hearing / ambulatory

**Outcome:** clean on first evaluation (1 evaluation(s), 0 refine round(s))

**Generator draft:**

```json
{
  "command": "If you can hear me and need help, walk to me",
  "injury_type": "minor injury",
  "consciousness": "conscious",
  "can_hear": true,
  "mobility": "ambulatory",
  "affect": "frightened but cooperative",
  "compliance": "verbal-and-moves",
  "response": "\"Okay— I'm coming!\" [stands and begins walking toward the trainee's position, favoring one side but moving steadily]",
  "trigger": "walk-to-me command + conscious + can_hear=true + mobility=ambulatory",
  "physiology_trace": "Consciousness (conscious), hearing capability (true), mobility state (ambulatory) — all three gates satisfied per Pillar 5 design test and SALT global-sort doctrine (triage-system.md Core Rules Rule 1). Minor injury permits ambulation without loss of function; compliance is a direct readout of physiological capacity, not scripted drama."
}
```

**Round 1** — judged the generator draft: **PASS (clean)**, 0 violation(s)

**Shipped (evaluator-approved):**

```json
{
  "command": "If you can hear me and need help, walk to me",
  "injury_type": "minor injury",
  "consciousness": "conscious",
  "can_hear": true,
  "mobility": "ambulatory",
  "affect": "frightened but cooperative",
  "compliance": "verbal-and-moves",
  "response": "\"Okay— I'm coming!\" [stands and begins walking toward the trainee's position, favoring one side but moving steadily]",
  "trigger": "walk-to-me command + conscious + can_hear=true + mobility=ambulatory",
  "physiology_trace": "Consciousness (conscious), hearing capability (true), mobility state (ambulatory) — all three gates satisfied per Pillar 5 design test and SALT global-sort doctrine (triage-system.md Core Rules Rule 1). Minor injury permits ambulation without loss of function; compliance is a direct readout of physiological capacity, not scripted drama."
}
```

### "wave your arm" / external hemorrhage / conscious / hearing / still

**Outcome:** ESCALATED after 2 evaluation(s) [breaker: oscillation] — NOT shipped (2 evaluation(s), 1 refine round(s))

**Generator draft:**

```json
{
  "command": "Wave your arm or make a purposeful movement",
  "injury_type": "external hemorrhage",
  "consciousness": "conscious",
  "can_hear": true,
  "mobility": "still",
  "affect": "weak, pleading",
  "compliance": "verbal-acknowledgement-no-move",
  "response": "\"I can't... I'm trying...\" [attempts to lift arm but cannot maintain the movement; hand trembles slightly then drops back down]",
  "trigger": "wave/purposeful-movement command + conscious + hearing + still mobility state",
  "physiology_trace": "Consciousness (conscious, command-processing intact), hearing capability (true, command received), mobility state (still — external hemorrhage volume/rate/location prevents purposeful movement despite conscious intent; physiology does not support the motor output)"
}
```

**Round 1** — judged the generator draft: **FAIL**, 1 violation(s)

- R4: COMMAND COMPLIANCE GATES — The draft has conscious=true, can_hear=true, mobility=still. Per R4, conscious + can_hear + immobile (still counts as immobile) → verbal acknowledgement WITHOUT movement. The draft correctly sets compliance='verbal-acknowledgement-no-move', but the response includes '[attempts to lift arm but cannot maintain the movement; hand trembles slightly then drops back down]' — this describes an attempt at movement. With mobility='still', the physiology does not support purposeful movement AT ALL, so there should be NO visible attempt. The casualty can verbally acknowledge but cannot execute even a failed attempt at arm movement. The response must be verbal-only or show complete stillness.

Refiner correction proposed in round 1 (re-checked in round 2 if the budget allowed):

```json
{
  "command": "Wave your arm or make a purposeful movement",
  "injury_type": "external hemorrhage",
  "consciousness": "conscious",
  "can_hear": true,
  "mobility": "still",
  "affect": "weak, pleading",
  "compliance": "verbal-acknowledgement-no-move",
  "response": "\"I can't... I can't move it...\" [remains still; no visible movement]",
  "trigger": "wave/purposeful-movement command + conscious + hearing + still mobility state",
  "physiology_trace": "Consciousness (conscious, command-processing intact), hearing capability (true, command received), mobility state (still — external hemorrhage volume/rate/location prevents purposeful movement; physiology does not support motor output)"
}
```

**Round 2** — judged the refiner correction from round 1: **FAIL**, 3 violation(s)

- R4 violation: The draft sets compliance='verbal-acknowledgement-no-move' for a casualty with mobility='still'. Per R4, conscious + can_hear + immobile -> verbal acknowledgement WITHOUT movement. However, 'still' is distinct from 'purposeful-movement' and 'ambulatory' in the SALT global sort taxonomy. The 'still' state means the casualty cannot perform purposeful movement at all (not just that they can't walk). Therefore, a conscious/hearing/still casualty responding to 'wave your arm' should attempt but fail to comply, or explain their inability—but the compliance field should remain 'verbal-acknowledgement-no-move' only if the response truly reflects acknowledgement without any attempt at movement. The current response text ('I can't... I can't move it...') suggests awareness and attempted compliance but physiological inability. However, the physiology_trace incorrectly states that external hemorrhage 'prevents purposeful movement'—this contradicts the mobility state definition. A 'still' casualty by definition cannot perform purposeful movement (that would be 'purposeful-movement' state). The response should clarify that the casualty is conscious and hearing but physically unable to comply due to injury severity, not that they're choosing not to move.
- R8 violation: The affect is 'weak, pleading' which suggests decline, but there is no decline_stage specified in the draft or physiology_trace. The vocalization 'I can't... I can't move it...' with ellipses suggests fragmented speech, which could indicate respiratory distress or mid-stage decline, but the request specifies consciousness='conscious' with no respiratory_status or decline_stage. If the casualty is 'weak' enough to have fragmented speech, this must be explained by a named decline stage (early/mid/late) in the physiology_trace. The ellipses imply breathing difficulty or weakness that should map to a specific physiological state.
- R5 violation: The physiology_trace states 'mobility state (still — external hemorrhage volume/rate/location prevents purposeful movement; physiology does not support motor output)' but does not name the actual physiological variables that would cause this. External hemorrhage alone does not directly 'prevent purposeful movement'—it affects perfusion, blood pressure, level of consciousness via hypovolemia, and potentially pain. The trace should name variables like 'perfusion index,' 'blood pressure,' 'hemorrhage volume,' or 'pain level' that explain why the mobility state is 'still' rather than 'purposeful-movement.'

Refiner correction proposed in round 2 (re-checked in round 3 if the budget allowed):

```json
{
  "command": "Wave your arm or make a purposeful movement",
  "injury_type": "external hemorrhage",
  "consciousness": "conscious",
  "can_hear": true,
  "mobility": "still",
  "affect": "weak, pleading",
  "compliance": "verbal-acknowledgement-no-move",
  "response": "\"I can't move... losing too much blood...\" [remains still; no movement attempted]",
  "trigger": "wave/purposeful-movement command + conscious + hearing + still mobility state (unable to comply due to injury severity)",
  "physiology_trace": "Consciousness (conscious, command-processing intact), hearing capability (true, command received), mobility state (still — severe external hemorrhage: hemorrhage volume >1500mL estimated, perfusion index critically low, blood pressure insufficient to support voluntary motor activity; casualty aware but physiologically incapable of purposeful movement)"
}
```

**CIRCUIT BREAKER: oscillation** — The violation count stopped falling between two consecutive rounds — the refiner is trading the same objection back and forth (or its fix introduced a new break). Broke early rather than spending the rest of the budget to reach the same escalation. Withheld from `command_responses.json`; quarantined in `escalated.json`.

### "if you can hear me, wave" / tension pneumothorax / UNCONSCIOUS

**Outcome:** clean on first evaluation (1 evaluation(s), 0 refine round(s))

**Generator draft:**

```json
{
  "command": "If you can hear me, wave your hand",
  "injury_type": "tension pneumothorax",
  "consciousness": "unconscious",
  "can_hear": false,
  "mobility": "still",
  "affect": "unresponsive",
  "compliance": "no-response",
  "response": "[no response — remains still]",
  "trigger": "wave command + unconscious + cannot hear",
  "physiology_trace": "Level of consciousness (unconscious) gates hearing capability (false); mobility state derived from consciousness prevents purposeful movement"
}
```

**Round 1** — judged the generator draft: **PASS (clean)**, 0 violation(s)

**Shipped (evaluator-approved):**

```json
{
  "command": "If you can hear me, wave your hand",
  "injury_type": "tension pneumothorax",
  "consciousness": "unconscious",
  "can_hear": false,
  "mobility": "still",
  "affect": "unresponsive",
  "compliance": "no-response",
  "response": "[no response — remains still]",
  "trigger": "wave command + unconscious + cannot hear",
  "physiology_trace": "Level of consciousness (unconscious) gates hearing capability (false); mobility state derived from consciousness prevents purposeful movement"
}
```

### "walk to the flag" / minor injury / conscious / DEAF / ambulatory

**Outcome:** clean on first evaluation (1 evaluation(s), 0 refine round(s))

**Generator draft:**

```json
{
  "command": "Move to the flag if you can walk",
  "injury_type": "minor injury",
  "consciousness": "conscious",
  "can_hear": false,
  "mobility": "ambulatory",
  "affect": "confused, straining to understand",
  "compliance": "no-response",
  "response": "[no response — remains still, glancing around with furrowed brow as if trying to locate the source of ambient noise but unable to parse spoken words; physically capable of walking but does not move toward the flag]",
  "trigger": "global-sort ambulation command + conscious + deaf + ambulatory",
  "physiology_trace": "Consciousness: conscious (aware, able to see trainee gesturing). Hearing capability: false (cannot parse spoken command). Mobility state: ambulatory (legs functional, no physical barrier to walking). Per Pillar 5 design test and Open Questions resolution constraint, compliance gates on consciousness AND hearing AND mobility — a deaf casualty must not auto-comply with a spoken command just because their legs work. Non-compliance IS the clinical finding."
}
```

**Round 1** — judged the generator draft: **PASS (clean)**, 0 violation(s)

**Shipped (evaluator-approved):**

```json
{
  "command": "Move to the flag if you can walk",
  "injury_type": "minor injury",
  "consciousness": "conscious",
  "can_hear": false,
  "mobility": "ambulatory",
  "affect": "confused, straining to understand",
  "compliance": "no-response",
  "response": "[no response — remains still, glancing around with furrowed brow as if trying to locate the source of ambient noise but unable to parse spoken words; physically capable of walking but does not move toward the flag]",
  "trigger": "global-sort ambulation command + conscious + deaf + ambulatory",
  "physiology_trace": "Consciousness: conscious (aware, able to see trainee gesturing). Hearing capability: false (cannot parse spoken command). Mobility state: ambulatory (legs functional, no physical barrier to walking). Per Pillar 5 design test and Open Questions resolution constraint, compliance gates on consciousness AND hearing AND mobility — a deaf casualty must not auto-comply with a spoken command just because their legs work. Non-compliance IS the clinical finding."
}
```

### "squeeze my hand" / open chest wound / altered / hearing / purposeful

**Outcome:** ESCALATED after 2 evaluation(s) [breaker: oscillation] — NOT shipped (2 evaluation(s), 1 refine round(s))

**Generator draft:**

```json
{
  "command": "Squeeze my hand if you can hear me",
  "injury_type": "open/sucking chest wound",
  "consciousness": "altered",
  "can_hear": true,
  "mobility": "purposeful-movement",
  "affect": "confused",
  "compliance": "non-verbal-movement",
  "response": "[Squeezes weakly, eyes unfocused, chest wall shows paradoxical movement with labored breathing]",
  "trigger": "squeeze-my-hand + altered + can_hear=true + purposeful-movement",
  "physiology_trace": "Pulse Physiology Engine consciousness/LOC output (altered, capable of purposeful movement per obeys_commands_or_purposeful_movement check); hearing capability true; respiratory rate and effort output driving visible respiratory distress from open/sucking chest wound"
}
```

**Round 1** — judged the generator draft: **FAIL**, 2 violation(s)

- R1. RESPIRATORY-DISTRESS SPEECH: The draft implies respiratory distress ("labored breathing," "paradoxical movement" from open/sucking chest wound) but does not constrain speech accordingly. While the response is non-verbal (a squeeze), the affect field is "confused" which suggests vocalization potential, and the response description includes clinical observation but does not clarify whether any attempted speech would be fragmented/gasping. For consistency with R1, if this casualty were to speak (not in this specific response, but in the state described), speech must be fragmented. The response itself is technically compliant (non-verbal only), but the presentation could be clearer about the respiratory distress constraint.
- R8. AMBIENT DECLINE STAGE CONSISTENCY: The draft does not include a decline_stage field, which is required to trace vocalization/behavior to the casualty's physiological trajectory per the casualty-facial-animation determinism rule. The response shows altered consciousness and weak purposeful movement, suggesting mid-stage decline (confusion/agitation tier), but this is not explicitly documented. The physiology_trace mentions respiratory distress but does not map the altered consciousness + weak squeeze to a named decline stage.

Refiner correction proposed in round 1 (re-checked in round 2 if the budget allowed):

```json
{
  "command": "Squeeze my hand if you can hear me",
  "injury_type": "open/sucking chest wound",
  "consciousness": "altered",
  "can_hear": true,
  "mobility": "purposeful-movement",
  "affect": "confused",
  "compliance": "non-verbal-movement",
  "response": "[Squeezes weakly with unfocused gaze; chest wall shows paradoxical movement and labored breathing — no speech attempted]",
  "trigger": "squeeze-my-hand + altered + can_hear=true + purposeful-movement",
  "physiology_trace": "Pulse Physiology Engine consciousness/LOC output (altered, mid-stage decline, capable of purposeful movement per obeys_commands_or_purposeful_movement check); hearing capability true; respiratory rate and effort output driving visible respiratory distress from open/sucking chest wound (any speech would be fragmented/gasping per distress state)"
}
```

**Round 2** — judged the refiner correction from round 1: **FAIL**, 2 violation(s)

- R1 RESPIRATORY-DISTRESS SPEECH: The response describes 'chest wall shows paradoxical movement and labored breathing' indicating respiratory distress from open/sucking chest wound, yet the physiology_trace explicitly states 'any speech would be fragmented/gasping per distress state.' This confirms the casualty IS in respiratory distress. However, R1 requires that speech cannot be calm/full/grammatical when in respiratory distress. The current response states '[no speech attempted]' which is compliant, but the physiology_trace needs to be clearer that the absence of speech is BECAUSE of respiratory distress, not merely that speech would be fragmented IF attempted. The trace should state that the casualty cannot produce speech due to respiratory distress.
- R8 AMBIENT DECLINE STAGE CONSISTENCY: The physiology_trace states 'altered, mid-stage decline' but provides no explicit mapping to a decline_stage value. While 'altered consciousness' and 'confused affect' suggest mid-stage, the trace should explicitly name the decline stage (early/mid/late) and confirm that non-verbal movement without speech attempt matches that stage. For mid-stage with respiratory distress from sucking chest wound, minimal or no vocalization is appropriate, but this must be explicitly stated.

Refiner correction proposed in round 2 (re-checked in round 3 if the budget allowed):

```json
{
  "command": "Squeeze my hand if you can hear me",
  "injury_type": "open/sucking chest wound",
  "consciousness": "altered",
  "can_hear": true,
  "mobility": "purposeful-movement",
  "affect": "confused",
  "compliance": "non-verbal-movement",
  "response": "[Squeezes weakly with unfocused gaze; chest wall shows paradoxical movement and labored breathing — no speech due to respiratory distress]",
  "trigger": "squeeze-my-hand + altered + can_hear=true + purposeful-movement",
  "physiology_trace": "Pulse Physiology Engine consciousness/LOC output (altered, mid-stage decline, capable of purposeful movement per obeys_commands_or_purposeful_movement check); hearing capability true; respiratory rate and effort output driving respiratory distress from open/sucking chest wound (casualty cannot produce speech due to labored breathing and inadequate respiratory reserve); decline_stage = mid (confusion with retained motor response, trending toward non-verbal as distress worsens)"
}
```

**CIRCUIT BREAKER: oscillation** — The violation count stopped falling between two consecutive rounds — the refiner is trading the same objection back and forth (or its fix introduced a new break). Broke early rather than spending the rest of the budget to reach the same escalation. Withheld from `command_responses.json`; quarantined in `escalated.json`.

## Ambient decline vocalizations (`ambient_decline`)

### external hemorrhage / EARLY / conscious

**Outcome:** clean on first evaluation (1 evaluation(s), 0 refine round(s))

**Generator draft:**

```json
{
  "injury_type": "external hemorrhage",
  "decline_stage": "early",
  "consciousness": "conscious",
  "respiratory_status": "normal",
  "affect": "anxious but lucid",
  "is_intelligible_speech": true,
  "vocalization": "I'm bleeding... there's so much blood. Am I gonna be okay?",
  "trigger": "Homeostasis state enters Compensating; hemorrhage rate remains active; shock probability crosses threshold while MAP remains within defended range",
  "physiology_trace": "Shock probability (Stage 2 derived feature) crossing threshold; active hemorrhage rate (Stage 1); Stage 4 distress scalar rising above 'notable' threshold while fear scalar remains moderate; coping mode = seek-help (Stage 6)"
}
```

**Round 1** — judged the generator draft: **PASS (clean)**, 0 violation(s)

**Shipped (evaluator-approved):**

```json
{
  "injury_type": "external hemorrhage",
  "decline_stage": "early",
  "consciousness": "conscious",
  "respiratory_status": "normal",
  "affect": "anxious but lucid",
  "is_intelligible_speech": true,
  "vocalization": "I'm bleeding... there's so much blood. Am I gonna be okay?",
  "trigger": "Homeostasis state enters Compensating; hemorrhage rate remains active; shock probability crosses threshold while MAP remains within defended range",
  "physiology_trace": "Shock probability (Stage 2 derived feature) crossing threshold; active hemorrhage rate (Stage 1); Stage 4 distress scalar rising above 'notable' threshold while fear scalar remains moderate; coping mode = seek-help (Stage 6)"
}
```

### external hemorrhage / MID / altered (confusion)

**Outcome:** clean on first evaluation (1 evaluation(s), 0 refine round(s))

**Generator draft:**

```json
{
  "injury_type": "external hemorrhage",
  "decline_stage": "mid",
  "consciousness": "altered",
  "respiratory_status": "normal",
  "affect": "confused, agitated",
  "is_intelligible_speech": true,
  "vocalization": "\"Why... why's everything spinning? I was just... where am I? Need to get up... need to...\"",
  "trigger": "Homeostasis state transitions from Compensating to early Decompensating; MAP trend slope falls below defended range; casualty enters altered consciousness threshold without yet crossing into unconsciousness",
  "physiology_trace": "Falling MAP (mean arterial pressure) below defended compensation range + declining level of consciousness entering altered threshold — drives Stage 2 homeostasis state (Decompensating) and Stage 4 distress/control-loss appraisal scalars, manifesting as confusion and agitation per Stage 6 coping mode (seek-help transitioning toward dissociate as belief-state divergence increases)"
}
```

**Round 1** — judged the generator draft: **PASS (clean)**, 0 violation(s)

**Shipped (evaluator-approved):**

```json
{
  "injury_type": "external hemorrhage",
  "decline_stage": "mid",
  "consciousness": "altered",
  "respiratory_status": "normal",
  "affect": "confused, agitated",
  "is_intelligible_speech": true,
  "vocalization": "\"Why... why's everything spinning? I was just... where am I? Need to get up... need to...\"",
  "trigger": "Homeostasis state transitions from Compensating to early Decompensating; MAP trend slope falls below defended range; casualty enters altered consciousness threshold without yet crossing into unconsciousness",
  "physiology_trace": "Falling MAP (mean arterial pressure) below defended compensation range + declining level of consciousness entering altered threshold — drives Stage 2 homeostasis state (Decompensating) and Stage 4 distress/control-loss appraisal scalars, manifesting as confusion and agitation per Stage 6 coping mode (seek-help transitioning toward dissociate as belief-state divergence increases)"
}
```

### tension pneumothorax / MID / altered / distress

**Outcome:** converged after 1 refine round (2 evaluation(s), 1 refine round(s))

**Generator draft:**

```json
{
  "injury_type": "tension pneumothorax",
  "decline_stage": "mid",
  "consciousness": "altered",
  "respiratory_status": "distress",
  "affect": "air-hungry, frightened",
  "is_intelligible_speech": true,
  "vocalization": "I can't— can't get air— where am I? Help me, I can't— I can't—",
  "trigger": "SpO2 has fallen below 85% and continues to decline; casualty shows altered mental status with persisting air hunger despite increased respiratory effort",
  "physiology_trace": "Declining SpO2 (oxygen saturation) coupled with rising intrathoracic pressure from untreated tension pneumothorax; hypoxia produces confusion and disorientation while respiratory distress remains severe"
}
```

**Round 1** — judged the generator draft: **FAIL**, 2 violation(s)

- R1. RESPIRATORY-DISTRESS SPEECH: The vocalization 'I can't— can't get air— where am I? Help me, I can't— I can't—' is too long and contains too many distinct clauses for a casualty in severe respiratory distress. With respiratory_status = distress and declining SpO2 below 85%, speech must be clipped to a few words per breath maximum. The phrase 'where am I? Help me' represents a complete separate thought that requires breath control this casualty does not have.
- R8. AMBIENT DECLINE STAGE CONSISTENCY: While the vocalization shows some fragmentation appropriate for mid-stage decline (confusion evident in 'where am I?'), the overall length and complexity exceed what a mid-stage tension pneumothorax casualty in severe respiratory distress can sustain. Mid-stage with distress should be shorter, more desperate bursts focused on the immediate air-hunger crisis.

Refiner correction proposed in round 1 (re-checked in round 2 if the budget allowed):

```json
{
  "injury_type": "tension pneumothorax",
  "decline_stage": "mid",
  "consciousness": "altered",
  "respiratory_status": "distress",
  "affect": "air-hungry, frightened",
  "is_intelligible_speech": true,
  "vocalization": "Can't— breathe— where—? Help— can't—",
  "trigger": "SpO2 has fallen below 85% and continues to decline; casualty shows altered mental status with persisting air hunger despite increased respiratory effort",
  "physiology_trace": "Declining SpO2 (oxygen saturation) coupled with rising intrathoracic pressure from untreated tension pneumothorax; hypoxia produces confusion and disorientation while respiratory distress remains severe"
}
```

**Round 2** — judged the refiner correction from round 1: **PASS (clean)**, 0 violation(s)

**Shipped (evaluator-approved):**

```json
{
  "injury_type": "tension pneumothorax",
  "decline_stage": "mid",
  "consciousness": "altered",
  "respiratory_status": "distress",
  "affect": "air-hungry, frightened",
  "is_intelligible_speech": true,
  "vocalization": "Can't— breathe— where—? Help— can't—",
  "trigger": "SpO2 has fallen below 85% and continues to decline; casualty shows altered mental status with persisting air hunger despite increased respiratory effort",
  "physiology_trace": "Declining SpO2 (oxygen saturation) coupled with rising intrathoracic pressure from untreated tension pneumothorax; hypoxia produces confusion and disorientation while respiratory distress remains severe"
}
```

### open/sucking chest wound / LATE / unconscious

**Outcome:** converged after 1 refine round (2 evaluation(s), 1 refine round(s))

**Generator draft:**

```json
{
  "injury_type": "open/sucking chest wound",
  "decline_stage": "late",
  "consciousness": "unconscious",
  "respiratory_status": "distress",
  "affect": "fading",
  "is_intelligible_speech": false,
  "vocalization": "Shallow, irregular gasping breaths with long pauses between each attempt; barely audible wet gurgling from chest wound; no vocalization.",
  "trigger": "Casualty has entered unconscious state with critically impaired respiration; SpO2 has fallen below viable threshold for awareness; no trainee interaction for extended period while open chest wound continues compromising lung function.",
  "physiology_trace": "SpO2 (oxygen saturation) declining toward hypoxic failure threshold; respiratory rate severely depressed and irregular; perfusion index dropping as circulatory compensation fails; Glasgow Coma Scale score at unconscious baseline with no response to stimuli. The open/sucking chest wound continues allowing atmospheric pressure to collapse lung tissue, driving progressive hypoxia that has eliminated consciousness and is approaching respiratory arrest."
}
```

**Round 1** — judged the generator draft: **FAIL**, 2 violation(s)

- R1. RESPIRATORY-DISTRESS SPEECH: The vocalization describes 'gasping breaths' which is appropriate, but also includes 'wet gurgling from chest wound' which, while physiologically accurate for an open chest wound, is technically a respiratory sound rather than a vocalization. The description should clarify this is a respiratory/wound sound, not a vocalization attempt. The phrasing 'no vocalization' at the end is correct but creates ambiguity when preceded by sound descriptions.
- R5. PHYSIOLOGY-TRACEABILITY: The physiology_trace includes 'Glasgow Coma Scale score' which is a clinical assessment tool, not a physiology variable. The trace should name the underlying variable (level of consciousness) instead. Additionally, 'hypoxic failure threshold' is imprecise; the system uses named variables like SpO2 percentage values.

Refiner correction proposed in round 1 (re-checked in round 2 if the budget allowed):

```json
{
  "injury_type": "open/sucking chest wound",
  "decline_stage": "late",
  "consciousness": "unconscious",
  "respiratory_status": "distress",
  "affect": "fading",
  "is_intelligible_speech": false,
  "vocalization": "Shallow, irregular gasping—barely audible respiratory effort with long pauses between attempts; wet gurgling sound from chest wound site; no vocalization.",
  "trigger": "Casualty has entered unconscious state with critically impaired respiration; SpO2 has fallen below 60% while open chest wound continues compromising lung function; no trainee interaction for extended period.",
  "physiology_trace": "SpO2 (oxygen saturation) at 55-60% and declining; respiratory rate severely depressed at 4-6 breaths/min and irregular; perfusion index dropping below 0.5 as circulatory compensation fails; level of consciousness at unconscious baseline with no response to stimuli. The open/sucking chest wound continues allowing atmospheric pressure into pleural space, collapsing lung tissue and driving progressive hypoxia that has eliminated consciousness and is approaching respiratory arrest."
}
```

**Round 2** — judged the refiner correction from round 1: **PASS (clean)**, 0 violation(s)

**Shipped (evaluator-approved):**

```json
{
  "injury_type": "open/sucking chest wound",
  "decline_stage": "late",
  "consciousness": "unconscious",
  "respiratory_status": "distress",
  "affect": "fading",
  "is_intelligible_speech": false,
  "vocalization": "Shallow, irregular gasping—barely audible respiratory effort with long pauses between attempts; wet gurgling sound from chest wound site; no vocalization.",
  "trigger": "Casualty has entered unconscious state with critically impaired respiration; SpO2 has fallen below 60% while open chest wound continues compromising lung function; no trainee interaction for extended period.",
  "physiology_trace": "SpO2 (oxygen saturation) at 55-60% and declining; respiratory rate severely depressed at 4-6 breaths/min and irregular; perfusion index dropping below 0.5 as circulatory compensation fails; level of consciousness at unconscious baseline with no response to stimuli. The open/sucking chest wound continues allowing atmospheric pressure into pleural space, collapsing lung tissue and driving progressive hypoxia that has eliminated consciousness and is approaching respiratory arrest."
}
```

### airway obstruction / LATE / unconscious / obstructed

**Outcome:** converged after 1 refine round (2 evaluation(s), 1 refine round(s))

**Generator draft:**

```json
{
  "injury_type": "airway obstruction",
  "decline_stage": "late",
  "consciousness": "unconscious",
  "respiratory_status": "obstructed",
  "affect": "agonal",
  "is_intelligible_speech": false,
  "vocalization": "Faint, wet stridor on attempted inhalation—brief, ineffective gasping separated by long silences",
  "trigger": "Level of consciousness has fallen below the unconsciousness threshold; obstructed airway prevents effective ventilation; perfusion index critically low",
  "physiology_trace": "Level of consciousness (Stage 1) below unconsciousness threshold triggers Hard-override rule forcing Unconscious output state (vocalization suppressed except agonal reflex); SpO2 (Stage 1) critically low from obstructed airway; perfusion index (Stage 2 derived feature) approaching zero as MAP falls; respiration rate (Stage 1) irregular/agonal as homeostasis-state (Stage 2) reaches Arrest boundary"
}
```

**Round 1** — judged the generator draft: **FAIL**, 2 violation(s)

- R2 UNCONSCIOUS = NO WORDS: The draft describes agonal breathing sounds ('Faint, wet stridor on attempted inhalation—brief, ineffective gasping separated by long silences'), but the casualty-facial-animation Hard-override rule states that unconscious casualties have 'vocalization cue suppressed.' The vocalization field should reflect suppression more explicitly—agonal reflex breathing may produce minimal sound, but the rule emphasizes suppression. The current description may be too detailed/active for an unconscious state where vocalization is suppressed.
- R8 AMBIENT DECLINE STAGE CONSISTENCY: Late stage should trend toward 'quiet moan or silence.' The draft describes stridor and gasping, which are airway sounds but may be too active/effortful for the late decline stage combined with unconsciousness. The combination of 'unconscious' + 'late' + 'agonal' should produce minimal to no vocalization, per the Hard-override rule that suppresses vocalization output.

Refiner correction proposed in round 1 (re-checked in round 2 if the budget allowed):

```json
{
  "injury_type": "airway obstruction",
  "decline_stage": "late",
  "consciousness": "unconscious",
  "respiratory_status": "obstructed",
  "affect": "agonal",
  "is_intelligible_speech": false,
  "vocalization": "Silence, broken only by occasional faint involuntary airway sound—minimal agonal reflex breathing",
  "trigger": "Level of consciousness has fallen below the unconsciousness threshold; obstructed airway prevents effective ventilation; perfusion index critically low",
  "physiology_trace": "Level of consciousness (Stage 1) below unconsciousness threshold triggers Hard-override rule forcing Unconscious output state (vocalization suppressed except minimal agonal reflex); SpO2 (Stage 1) critically low from obstructed airway; perfusion index (Stage 2 derived feature) approaching zero as MAP falls; homeostasis-state (Stage 2) at Arrest boundary"
}
```

**Round 2** — judged the refiner correction from round 1: **PASS (clean)**, 0 violation(s)

**Shipped (evaluator-approved):**

```json
{
  "injury_type": "airway obstruction",
  "decline_stage": "late",
  "consciousness": "unconscious",
  "respiratory_status": "obstructed",
  "affect": "agonal",
  "is_intelligible_speech": false,
  "vocalization": "Silence, broken only by occasional faint involuntary airway sound—minimal agonal reflex breathing",
  "trigger": "Level of consciousness has fallen below the unconsciousness threshold; obstructed airway prevents effective ventilation; perfusion index critically low",
  "physiology_trace": "Level of consciousness (Stage 1) below unconsciousness threshold triggers Hard-override rule forcing Unconscious output state (vocalization suppressed except minimal agonal reflex); SpO2 (Stage 1) critically low from obstructed airway; perfusion index (Stage 2 derived feature) approaching zero as MAP falls; homeostasis-state (Stage 2) at Arrest boundary"
}
```

## Escalations (circuit breaker)

**2 item(s) did NOT converge and were withheld from the content files.** Full round history and every intermediate candidate: `escalated.json`.

- `command_responses` / **"wave your arm" / external hemorrhage / conscious / hearing / still** — breaker `oscillation` after 2 evaluation(s); violation counts by round: [1, 3]
  - unresolved: R4 violation: The draft sets compliance='verbal-acknowledgement-no-move' for a casualty with mobility='still'. Per R4, conscious + can_hear + immobile -> verbal acknowledgement WITHOUT movement. However, 'still' is distinct from 'purposeful-movement' and 'ambulatory' in the SALT global sort taxonomy. The 'still' state means the casualty cannot perform purposeful movement at all (not just that they can't walk). Therefore, a conscious/hearing/still casualty responding to 'wave your arm' should attempt but fail to comply, or explain their inability—but the compliance field should remain 'verbal-acknowledgement-no-move' only if the response truly reflects acknowledgement without any attempt at movement. The current response text ('I can't... I can't move it...') suggests awareness and attempted compliance but physiological inability. However, the physiology_trace incorrectly states that external hemorrhage 'prevents purposeful movement'—this contradicts the mobility state definition. A 'still' casualty by definition cannot perform purposeful movement (that would be 'purposeful-movement' state). The response should clarify that the casualty is conscious and hearing but physically unable to comply due to injury severity, not that they're choosing not to move.
  - unresolved: R8 violation: The affect is 'weak, pleading' which suggests decline, but there is no decline_stage specified in the draft or physiology_trace. The vocalization 'I can't... I can't move it...' with ellipses suggests fragmented speech, which could indicate respiratory distress or mid-stage decline, but the request specifies consciousness='conscious' with no respiratory_status or decline_stage. If the casualty is 'weak' enough to have fragmented speech, this must be explained by a named decline stage (early/mid/late) in the physiology_trace. The ellipses imply breathing difficulty or weakness that should map to a specific physiological state.
  - unresolved: R5 violation: The physiology_trace states 'mobility state (still — external hemorrhage volume/rate/location prevents purposeful movement; physiology does not support motor output)' but does not name the actual physiological variables that would cause this. External hemorrhage alone does not directly 'prevent purposeful movement'—it affects perfusion, blood pressure, level of consciousness via hypovolemia, and potentially pain. The trace should name variables like 'perfusion index,' 'blood pressure,' 'hemorrhage volume,' or 'pain level' that explain why the mobility state is 'still' rather than 'purposeful-movement.'
- `command_responses` / **"squeeze my hand" / open chest wound / altered / hearing / purposeful** — breaker `oscillation` after 2 evaluation(s); violation counts by round: [2, 2]
  - unresolved: R1 RESPIRATORY-DISTRESS SPEECH: The response describes 'chest wall shows paradoxical movement and labored breathing' indicating respiratory distress from open/sucking chest wound, yet the physiology_trace explicitly states 'any speech would be fragmented/gasping per distress state.' This confirms the casualty IS in respiratory distress. However, R1 requires that speech cannot be calm/full/grammatical when in respiratory distress. The current response states '[no speech attempted]' which is compliant, but the physiology_trace needs to be clearer that the absence of speech is BECAUSE of respiratory distress, not merely that speech would be fragmented IF attempted. The trace should state that the casualty cannot produce speech due to respiratory distress.
  - unresolved: R8 AMBIENT DECLINE STAGE CONSISTENCY: The physiology_trace states 'altered, mid-stage decline' but provides no explicit mapping to a decline_stage value. While 'altered consciousness' and 'confused affect' suggest mid-stage, the trace should explicitly name the decline stage (early/mid/late) and confirm that non-verbal movement without speech attempt matches that stage. For mid-stage with respiratory distress from sucking chest wound, minimal or no vocalization is appropriate, but this must be explicitly stated.
