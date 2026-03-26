class StrategyMCP:
    def __init__(self):
        self.reset()

    def reset(self):
        self.step = 0
        self.history = []
        self.is_finished = False
        self.is_reflecting = False
        self.reflection_confirmed = False

    def start_session(self, first_question):
        self.history.append({"role": "consultant", "content": first_question})
        self.step = 1

    def add_user_message(self, message):
        self.history.append({"role": "user", "content": message})
        self.step += 1

    def add_consultant_message(self, message):
        self.history.append({"role": "consultant", "content": message})

    def get_context(self):
        context_str = ""
        for turn in self.history:
            role = "Consultant" if turn['role'] == "consultant" else "User"
            context_str += f"{role}: {turn['content']}\n\n"
        return context_str

    def should_reflect(self):
        # Reflect after exactly 5 user messages — tight, focused session
        return self.step >= 6 and not self.is_reflecting

    def mark_reflecting(self):
        self.is_reflecting = True

    def mark_confirmed(self):
        self.reflection_confirmed = True
        self.is_finished = True

    def is_complete(self):
        return self.is_finished

    def get_step(self):
        return self.step