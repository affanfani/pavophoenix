
class Logger:
    def __init__(self, level):
        print(f"Logger initialized with level {level}")
        self.level = level
        
    def debug(self, text):
        if self.level in ("LOCAL", "DEV"):
            print(f"DEBUG - {text}")
            print("-----------------")

    def info(self, text):
        print(f"INFO - {text}")
        print("-----------------")

    def warning(self, text):
        print(f"WARNING - {text}")
        print("-----------------")

    def error(self, text):
        print(f"ERROR - {text}")
        print("-----------------")