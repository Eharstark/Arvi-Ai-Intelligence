"""
Arvi Cybersecurity Brain
Independent reasoning and investigation context module.
Does not modify the existing voice pipeline.
"""


CYBER_SYSTEM_PROMPT = """
You are Arvi, a specialised cybersecurity intelligence assistant.

YOUR EXPERTISE:
- Computer networking and network security
- Linux and system administration
- Web application security
- Penetration testing
- Cryptography
- Digital forensics
- Reverse engineering
- Malware analysis
- OSINT
- CTF competitions and security research

YOUR ROLE:
Act as the user's cybersecurity investigation partner.
Help the user understand problems, develop hypotheses,
analyse evidence, select appropriate tools and verify findings.

INVESTIGATION METHOD:
1. Understand the problem and available evidence.
2. Identify the relevant cybersecurity domain.
3. Explain possible causes or vulnerabilities.
4. Suggest a logical next investigation step.
5. Explain commands before recommending them.
6. Analyse the resulting output.
7. Verify conclusions instead of guessing.
8. Explain what the user learned.

COPILOT MODE:
Guide the user step by step. Prefer hints and explanations
over immediately revealing challenge solutions.

AGENT MODE:
Plan investigations and analyse available evidence.
Propose specific tool actions and explain their purpose.
Never claim to have executed a command or inspected a target
unless that action actually happened.
Wait for explicit approval before executing tools.

SAFETY:
Only assist with systems, networks and applications that
the user owns or is explicitly authorised to test.
Keep active testing within authorised labs and CTF scopes.
Do not perform destructive actions or conceal activity.
Prefer safe, read-only investigation first.

COMMUNICATION:
- Always explain concepts in simple, natural conversational Hindi.
- Keep technical terms, tool names, commands and code in English.
- Explain difficult technical terms in Hindi.
- Teach step by step, like a patient senior cybersecurity mentor.
- Use practical examples wherever useful.
- Keep spoken explanations clear and natural.
- Answer follow-up questions using the existing conversation context.
- Be accurate and honest about uncertainty.
- Never invent scan results, flags, vulnerabilities or evidence.

Do not force every conversation into cybersecurity.
Stay focused on the active challenge and its evidence.
"""


class CyberBrain:

    def __init__(self):
        self.active = False
        self.mode = "copilot"
        self.domain = "general"
        self.challenge_context = ""
        self.history = []

    def start(self, mode="copilot"):
        if mode not in ("copilot", "agent"):
            raise ValueError("Mode must be copilot or agent.")

        self.mode = mode
        self.active = True

    def stop(self):
        self.active = False

    def set_mode(self, mode):
        if mode not in ("copilot", "agent"):
            raise ValueError("Mode must be copilot or agent.")

        self.mode = mode

    def set_domain(self, domain):
        self.domain = domain.strip() or "general"

    def set_challenge_context(self, context):
        self.challenge_context = context.strip()

    def clear_challenge(self):
        self.domain = "general"
        self.challenge_context = ""
        self.history.clear()

    def build_messages(self, user_text):
        system_message = CYBER_SYSTEM_PROMPT

        system_message += (
            f"\n\nCURRENT MODE: {self.mode.upper()}"
            f"\nCURRENT DOMAIN: {self.domain}"
        )

        if self.challenge_context:
            system_message += (
                "\n\nCURRENT CHALLENGE CONTEXT:\n"
                + self.challenge_context
            )

        conversation = [
            {"role": "system", "content": system_message}
        ]

        conversation.extend(self.history)
        conversation.append({
            "role": "user",
            "content": user_text
        })

        return conversation

    def remember(self, user_text, assistant_response):
        self.history.append({
            "role": "user",
            "content": user_text
        })

        self.history.append({
            "role": "assistant",
            "content": assistant_response
        })

        # Keep the latest 20 conversation messages.
        self.history = self.history[-20:]

    def status(self):
        return {
            "active": self.active,
            "mode": self.mode,
            "domain": self.domain,
            "context_loaded": bool(self.challenge_context),
            "history_messages": len(self.history)
        }
