"""Review questions tied to the evidence in each renewal file."""

PROMPTS = {
    "HW-27": (
        "How does the requested flood limit compare with the draft sublimit, and who must review the difference?",
        "Which dock barrier tests and drainage records are missing from the warehouse inspection?",
        "Does the 2024 flood payment reduce the proposed 2027 annual aggregate? Cite the review.",
    ),
    "CG-27": (
        "What failed when both compressors called for cooling, and what test would resolve the concern?",
        "Which growers’ claims may overlap with the cold store’s flood claim?",
        "What agreements are needed before adding customer fruit to the deductible base?",
    ),
    "BR-27": (
        "Which roof materials conflict with the broker’s declaration, and what proof of repairs is missing?",
        "Would voluntary cancellations qualify under the wildfire access extension?",
        "Which smoke cleanup costs did the adjuster accept, and which charges were withdrawn?",
    ),
    "MT-27": (
        "How does the flood minimum affect the broker’s estimate for the print studio?",
        "What evidence confirms that the rolls and press controls were moved above floor level?",
        "Why did the drain backup notice close without an indemnity payment?",
    ),
    "SL-27": (
        "What meter records would distinguish wildfire repair downtime from grid curtailment?",
        "Which vegetation controls need attention beneath the east array?",
        "How does the wildfire deductible compare with the occurrence limit, and why was capacity review requested?",
    ),
    "QP-27": (
        "How should the lender’s lease numbers be matched to the lathe serial numbers before renewal?",
        "Which cable penetration still needs inspection for flood exposure?",
        "How did the salvage credit affect the prior water damage settlement?",
    ),
    "AC-27": (
        "What cleaning trial evidence supports the smoke damage claim for porous clay?",
        "How does the smoke extension treat customer artwork versus owned pieces?",
        "Why does the prior payment provide little guidance on the proposed wildfire deductible?",
    ),
    "DL-27": (
        "Why is the flood claim still open, and what does the outstanding reserve cover?",
        "What overnight alarm test must the data hall complete after the missed alert?",
        "How does the draft treat emergency rack relocation and contractual service credits?",
    ),
    "MF-27": (
        "When would the peak stock option change the wildfire deductible, and what approval is required?",
        "What evidence would resolve the overflow carton storage concern?",
        "How did the adjuster distinguish damaged packaging from standing crops?",
    ),
    "VS-27": (
        "Which follow-up records resolved the charging cabinet inspection finding?",
        "Would an evacuation advisory alone trigger temporary workshop hire under the wildfire terms?",
        "Which assets are excluded from the depot’s declared contents?",
    ),
}


def prompts_for(case):
    if case is None:
        return (
            "Which open claims have outstanding reserves? List the paid and reserved amounts by account.",
            "Which flood renewals need further testing of pumps, generators or alarms?",
            "Which wildfire inspections identified roof or vegetation concerns, and what follow-up is required?",
        )
    calculation = (f"How is the proposed {case['peril'].lower()} deductible calculated for "
                   f"{case['name']}? Show the declared values, rate and minimum.")
    return (calculation, *PROMPTS[case["code"]])
