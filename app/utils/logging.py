class Logger:
    def __init__(self, level):
        print(f"Logger initialized with level {level}")
        self.level = level
        
    def debug(self, text, divider=False):
        if self.level in ("LOCAL", "DEV"):
            self.print_log(f"DEBUG - {text}", divider)

    def info(self, text, divider=False):
        self.print_log(f"INFO - {text}", divider)
    
    def warning(self, text, divider=False):
        self.print_log(f"WARNING - {text}", divider)
    
    def error(self, text, divider=False):
        self.print_log(f"ERROR - {text}", divider)
    
    def print_log(self, text, divider=False):
        print(f"{text}")
        if divider:
            print("-----------------")