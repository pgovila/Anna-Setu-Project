"""
Template Alert Compiler & Formatter for Anna-Setu.
Synthesizes compliance check results, retrieved statutory clauses,
and logistics metadata into broadcast notifications and audit manifests.
"""

import json
import urllib.request
from typing import Dict, Any, Optional, List


class TemplateAlertCompiler:
    """
    Template-based alert compiler that generates compliant
    WhatsApp/SMS alerts, campus gate passes, and audit log records.
    Does not use an LLM or IBM Granite model - output is assembled from
    structured templates populated with evaluation data.
    """

    SYSTEM_PROMPT = (
        "You are the messaging assistant for Anna-Setu, a campus food-redistribution system. "
        "Your task is to convert structured surplus-food data into a short, clear, and warm "
        "broadcast message for a verified shelter coordinator.\n\n"
        "Rules:\n"
        "1. Use only the facts provided in the input data. Never invent quantities, times, food items, or locations.\n"
        "2. Always state the safe-pickup-by time exactly as given.\n"
        "3. Reference the retrieved compliance note in one short line so the coordinator knows the food has been checked against safety guidelines.\n"
        "4. Keep the message under 60 words, in plain, respectful language suitable for WhatsApp/SMS.\n"
        "5. End with a clear call to action (how to confirm pickup).\n"
        "6. Do not include any student-identifying or personal data."
    )

    def compile_shelter_alert(
        self,
        eval_result: Dict[str, Any],
        pickup_location: str,
        facility_place: Optional[str] = None,
        meal_type: Optional[str] = None
    ) -> str:
        """
        Generates the standard shelter broadcast message following IBM Granite template.
        """
        status = eval_result["status"]
        params = eval_result["parameters"]
        timeline = eval_result["timeline"]
        compliance_note = eval_result["compliance_note"]

        full_location = f"{facility_place} ({pickup_location})" if facility_place else pickup_location
        meal_str = f" from {meal_type.title()} service" if meal_type else ""

        if status == "NON_COMPLIANT_REJECTED":
            return (
                "⚠️ *Surplus Redistribution Cancelled - Anna-Setu Safety Block*\n\n"
                f"Notice: The proposed surplus batch of {params['item']}{meal_str} ({int(params['servings'])} servings) "
                f"did NOT clear safety compliance checks.\n\n"
                f"Reason: {eval_result['reason']}\n\n"
                f"Action Taken: {eval_result['lnn_action']}\n\n"
                "In compliance with FSSAI regulations and LNN bylaws, this batch will not be dispatched to shelters."
            )

        urgency_flag = " [URGENT DISPATCH]" if status == "COMPLIANT_URGENT" else ""

        message = (
            f"🍽️ *Surplus Food Alert{urgency_flag} - Anna-Setu*\n\n"
            f"Hi {params['shelter']} team, we have {int(params['servings'])} servings of {params['item']}{meal_str} "
            f"ready for pickup, prepared at {timeline['time_prepared']} and safe until {timeline['safe_pickup_by']} "
            f"({compliance_note}).\n\n"
            f"📍 *Pickup point:* {full_location}.\n\n"
            f"Please reply *YES* to confirm pickup, or call the manager directly to adjust the arrival window. "
            f"Thank you for partnering with us!"
        )
        return message

    def compile_fssai_audit_manifest(
        self,
        eval_result: Dict[str, Any],
        pickup_location: str,
        facility_place: Optional[str] = None,
        meal_type: Optional[str] = None
    ) -> str:
        """
        Generates the formal FSSAI Form B and LNN Campus Gate Pass Audit Record.
        """
        params = eval_result["parameters"]
        timeline = eval_result["timeline"]

        full_location = f"{facility_place} ({pickup_location})" if facility_place else pickup_location
        meal_line = f"MEAL SERVICE:        {meal_type.upper()}\n" if meal_type else ""
        facility_line = f"DINING FACILITY:     {facility_place}\n" if facility_place else ""

        temp_str = ""
        if timeline.get("measured_temp_celsius") is not None:
            temp_str = f"MEASURED TEMPERATURE: {timeline['measured_temp_celsius']:.1f}°C ({timeline.get('temp_status_summary', 'VERIFIED')})\n"

        clauses_str = ""
        for rule in eval_result.get("retrieved_rules", []):
            clauses_str += f"- [{rule.get('id', 'REF')}] {rule.get('clause', '')} (Match Score: {rule.get('relevance_score', 0):.2f})\n"

        manifest = (
            "======================================================================\n"
            "   ANNA-SETU OFFICIAL SURPLUS FOOD HANDOVER REGISTER (SCHEDULE II)\n"
            "   Food Safety & Standards (Recovery & Distribution of Surplus Food) 2019\n"
            "======================================================================\n\n"
            f"BATCH STATUS:          {eval_result['badge']}\n"
            "BATCH NUMBER:          [AUTO-ASSIGNED ON GATE PASS / ENTER LOT #]\n"
            f"{facility_line}"
            f"{meal_line}"
            f"PRODUCT / FOOD ITEM:   {params['item']} ({params['category']})\n"
            f"HANDLING STATE:        {params.get('handling_state', 'back_kitchen').upper()}\n"
            f"QUANTITY / SERVINGS:   {int(params['servings'])} Portions (~{int(params['servings'])*0.35:.1f} kg)\n"
            f"STORAGE CONDITION:     {params['storage_condition'].upper()}\n"
            f"{temp_str}"
            f"MFG / PREP TIME:       {timeline['time_prepared']} IST\n"
            f"VERIFICATION TIME:     {timeline['assessment_time']} IST (Elapsed: {timeline['elapsed_minutes']} mins)\n"
            f"TRANSIT ESTIMATE:      {timeline['transit_minutes']} mins (Corridor: Zone {params['origin_zone']} -> Zone {params['dest_zone']})\n"
            f"BEST-BEFORE / CONSUME: {timeline['safe_pickup_by']} IST\n"
            f"DISPATCH LOCATION:     {full_location}\n"
            f"DISTRIBUTION ORG:      {params['shelter']}\n"
            "RECIPIENT FSSAI REG:   _________________________ (Confirm before dispatch)\n\n"
            "STATUTORY COMPLIANCE CITATIONS (RETRIEVED):\n"
            f"{clauses_str}\n"
            "OPERATIONAL DIRECTIVE:\n"
            f"Compliance Note:       {eval_result['compliance_note']}\n"
            f"LNN Municipal Action:  {eval_result['lnn_action']}\n\n"
            "FBO ACCOUNTABILITY NOTICE (SCHEDULE II COMPLIANCE):\n"
            "This record supports, and does not replace, the Food Business Operator's\n"
            "Food Safety Management System (FSMS). The mess manager remains accountable\n"
            "for hygiene checks, temperature logging, and recipient FSSAI verification.\n"
            "======================================================================\n"
            "DISPATCH SIGN-OFF: ___________________    RECIPIENT SIGN-OFF: ___________________\n"
            "Mess Manager (Donor FBO)                  Verified Shelter / NGO Coordinator\n"
            "======================================================================"
        )
        return manifest

    def compile_rag_qa_answer(self, query: str, retrieved_rules: list) -> Dict[str, Any]:
        """
        Synthesizes an authoritative, structured regulatory guidance response
        grounded in the retrieved statutory clauses (FSSAI 2019 & LNN By-Laws).
        """
        if not retrieved_rules:
            return {
                "query": query,
                "answer_markdown": (
                    "### ⚠️ No Direct Regulatory Match Found\n\n"
                    "The regulatory search index did not identify a direct statutory provision matching this exact scenario. "
                    "Please consult standard FSSAI Surplus Food Regulations (2019) or contact the campus Food Safety Officer."
                ),
                "citations": [],
                "confidence_score": 0.0
            }

        top_rule = retrieved_rules[0]
        top_score = top_rule.get("relevance_score", 0.0)

        citations = []
        for r in retrieved_rules:
            citations.append({
                "id": r.get("id"),
                "authority": r.get("source_authority"),
                "clause": r.get("clause"),
                "title": r.get("title"),
                "score": r.get("relevance_score", 0.0)
            })

        primary_clause = f"[{top_rule.get('id')}] {top_rule.get('clause')}"
        authority = top_rule.get("source_authority", "FSSAI")
        framework = top_rule.get("framework", "Food Safety Regulations")

        answer_parts = [
            f"### 🛡️ Statutory Compliance Verdict: Grounded in {authority}\n",
            f"**Query:** *\"{query}\"*\n",
            f"**Primary Legal Authority:** {authority} ({framework}) | **Clause:** `{primary_clause}`\n",
            f"\n#### 📜 Executive Regulatory Guidance:",
            f"> {top_rule.get('text')}\n",
            f"#### ⏱️ Key Statutory Thresholds & Mandates:"
        ]

        threshold_bullets = []
        for r in retrieved_rules:
            rule_text = r.get("text", "")
            
            if "2-hour" in rule_text or "4-hour" in rule_text or "holding time" in rule_text.lower():
                threshold_bullets.append("- **Holding Timeline (FSSAI Reg 4(2)):** Strict 2h safe redistribution window; 4h absolute rejection ceiling for ambient cooked food.")
            if "danger zone" in rule_text.lower() or "5°C" in rule_text or "65°C" in rule_text:
                threshold_bullets.append("- **Temperature Control (FSSAI Reg 4(3)):** Bacterial danger zone is 5°C to 65°C. Hot holding must stay >= 65°C; cold holding <= 5°C.")
            if "transit" in rule_text.lower() or "45 minute" in rule_text.lower() or "corridor" in rule_text.lower():
                threshold_bullets.append("- **Municipal Transit Limit (LNN Sec 14):** Maximum 45 minutes across Lucknow municipal corridors; insulated thermal containers required for longer routes.")
            if "dumping" in rule_text.lower() or "fine" in rule_text.lower() or "penalty" in rule_text.lower() or "25,000" in rule_text:
                threshold_bullets.append("- **Municipal Waste Penalties (LNN Sec 10):** Commercial dumping in city bins strictly banned; spot penalties of ₹5,000 to ₹25,000.")
            if "compost" in rule_text.lower() or "biomethanation" in rule_text.lower() or "non-compliant" in rule_text.lower():
                threshold_bullets.append("- **Zero-Landfill Diversion (LNN Sec 18):** Unsafe/expired food must be diverted to campus aerobic composting or LNN biomethanation.")
            if "indemnity" in rule_text.lower() or "good samaritan" in rule_text.lower() or "liability" in rule_text.lower():
                threshold_bullets.append("- **Legal Protection (FSSAI Reg 4(5)):** Good Samaritan immunity protects donors acting in good faith from civil and criminal liability.")
            if "form b" in rule_text.lower() or "register" in rule_text.lower():
                threshold_bullets.append("- **Mandatory Audit Trail (FSSAI Reg 7):** Form B Surplus Food Handover Register must be recorded and archived for 1 year.")

        threshold_bullets = list(dict.fromkeys(threshold_bullets))
        if not threshold_bullets:
            threshold_bullets.append("- **Operational Mandate:** Follow strict temperature logging, hygiene compliance, and shelter handoff verification.")

        answer_parts.extend(threshold_bullets)

        answer_parts.append("\n#### 🏛️ Supporting Statutory Clauses Cited:")
        for r in retrieved_rules:
            answer_parts.append(f"- **[{r.get('id')}] {r.get('clause')}:** {r.get('title')} *(Relevance Score: `{r.get('relevance_score', 0):.3f}`)*")

        answer_markdown = "\n".join(answer_parts)

        return {
            "query": query,
            "answer_markdown": answer_markdown,
            "primary_clause": primary_clause,
            "authority": authority,
            "citations": citations,
            "confidence_score": top_score
        }

    def synthesize_llm_qa(
        self,
        query: str,
        retrieved_rules: list,
        api_url: str,
        api_key: str,
        model_id: str = "ibm/granite-3-8b-instruct",
    ) -> Optional[str]:
        """
        Optional live LLM synthesis over retrieved FSSAI/LNN clauses using an OpenAI-compatible
        chat completions endpoint (e.g. IBM watsonx / Granite or OpenAI gateway).
        Returns None cleanly on error so deterministic template fallback takes over.
        """
        if not api_url or not api_key or not retrieved_rules:
            return None
        context = "\n".join(
            f"[{r.get('id')}] {r.get('clause')}: {r.get('text')}" for r in retrieved_rules
        )
        payload = {
            "model": model_id,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are Anna-Setu's food-safety assistant. Answer strictly from the provided "
                        "FSSAI and Lucknow Nagar Nigam clauses. Cite clause IDs verbatim and never invent limits."
                    ),
                },
                {"role": "user", "content": f"Question: {query}\n\nRetrieved Clauses:\n{context}"},
            ],
            "temperature": 0.1,
            "max_tokens": 350,
        }
        try:
            req = urllib.request.Request(
                api_url.strip(),
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {api_key.strip()}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            choices = data.get("choices") or []
            if choices and "message" in choices[0]:
                return str(choices[0]["message"].get("content", "")).strip() or None
        except Exception:
            return None
        return None


# Back-compat alias so code that still imports GraniteAlertCompiler works unchanged.
GraniteAlertCompiler = TemplateAlertCompiler

