"""
Arvi Intelligence Router
Fast and deep reasoning using the existing Groq client.
Independent of the voice pipeline.
"""


class IntelligenceRouter:

    DEEP_HINTS = (
        "analyse", "analyze", "investigate", "debug",
        "root cause", "architecture", "reverse engineer",
        "forensic", "ctf", "vulnerability", "malware",
        "packet capture", "pcap", "logs", "trace",
        "step by step", "deep analysis", "compare approaches",
        "review this code", "security assessment"
    )

    def __init__(self, client, model):
        self.client = client
        self.model = model

    def classify(self, user_text, mode="normal"):
        text = user_text.lower()

        if mode == "agent":
            return "deep"

        if any(hint in text for hint in self.DEEP_HINTS):
            return "deep"

        if len(text) > 500:
            return "deep"

        return "fast"

    def _call_model(
        self,
        messages,
        max_tokens,
        temperature=0.3,
        reasoning_effort="low"
    ):
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            reasoning_effort=reasoning_effort,
            include_reasoning=False,
            max_completion_tokens=max_tokens,
            temperature=temperature
        )

        answer = response.choices[0].message.content
        return answer.strip() if answer else ""

    def generate_stream(self, messages, user_text):
        """Yield visible response text as Groq generates it."""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            reasoning_effort="low",
            include_reasoning=False,
            max_completion_tokens=1200,
            temperature=0.5,
            stream=True
        )

        received_text = False

        for chunk in response:
            if not chunk.choices:
                continue

            content = chunk.choices[0].delta.content

            if content:
                received_text = True
                yield content

        if not received_text:
            raise RuntimeError(
                "The streaming model returned an empty answer."
            )

    def generate(self, messages, user_text, mode="normal"):
        level = self.classify(user_text, mode)

        print(f"\n🧠 Arvi reasoning path: {level.upper()}")

        # FAST PATH
        if level == "fast":
            answer = self._call_model(
                messages,
                max_tokens=1200,
                temperature=0.5,
                reasoning_effort="low"
            )

            if not answer:
                raise RuntimeError("The AI model returned an empty answer.")

            return answer

        # DEEP PATH - PASS 1: Initial analysis
        print("🔍 Deep analysis: initial reasoning...")

        analysis_messages = list(messages)
        analysis_messages.insert(1, {
            "role": "system",
            "content": (
                "Provide a thorough, technically accurate analysis. "
                "Consider relevant possibilities, evidence, assumptions, "
                "alternative explanations and uncertainty. "
                "For cybersecurity questions, use an investigation-led "
                "approach. Never invent facts, scan results or evidence. "
                "Do not claim to have executed tests."
            )
        })

        draft = self._call_model(
            analysis_messages,
            max_tokens=6000,
            temperature=0.3,
            reasoning_effort="medium"
        )

        if not draft:
            raise RuntimeError(
                "Initial reasoning returned no visible answer. "
                "Check the model completion budget."
            )

        # DEEP PATH - PASS 2: Critique and refinement
        print("🧪 Deep analysis: reviewing and improving...")

        review_messages = list(messages)
        review_messages.insert(0, {
            "role": "system",
            "content": (
                "You are Arvi's technical answer-quality reviewer. "
                "Review the proposed answer for accuracy, completeness, "
                "missing investigation steps, unsupported assumptions, "
                "clarity and uncertainty. Correct weaknesses without "
                "inventing facts or claiming external verification. "
                "Preserve useful technical detail. Return the improved "
                "final answer, not your private reasoning."
            )
        })

        review_messages.append({
            "role": "assistant",
            "content": draft
        })

        review_messages.append({
            "role": "user",
            "content": (
                "Critically review the proposed answer to my original "
                "question. Produce the strongest accurate and useful "
                "final answer. Explain important limitations clearly."
            )
        })

        try:
            improved = self._call_model(
                review_messages,
                max_tokens=3000,
                temperature=0.2,
                reasoning_effort="low"
            )

            if improved:
                return improved

        except Exception as error:
            print(
                "⚠️ Refinement unavailable; using initial answer: "
                f"{error}"
            )

        return draft
