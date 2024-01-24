from pathlib import Path
import json, re, requests

directory = Path("./tests/benjamin/cases")


def main():
    files = sorted(directory.glob("*"))

    for filename in files:
        if str(filename).endswith("-response.json"):
            continue

        with open(filename, "r") as f:
            json_string = f.read()
        decoder = TestDecoder()
        data = decoder.decode(json_string)
        endpoint = (
            "/".join(data["endpoint"])
            if isinstance(data["endpoint"], list)
            else f"{data['endpoint']}/"
        )
        url = f"http://127.0.0.1:8000/api/v1/{endpoint}"
        request = data.get("request_body", None)
        if data["method"] == "post":
            response = requests.post(url, json=request)
        elif data["method"] == "patch":
            response = requests.patch(url, json=request)
        elif data["method"] == "get":
            response = requests.get(url)
        response_file = re.sub(r"\.json$", "-response.json", str(filename))
        with open(response_file, "w+") as f:
            json.dump(response.json(), f, indent=4)


class TestDecoder(json.JSONDecoder):
    def __init__(self, *args, **kwargs):
        json.JSONDecoder.__init__(self, *args, **kwargs)

    def decode(self, json_string):
        obj = json.loads(json_string)
        return self._process_object(obj)

    def _process_object(self, obj):
        if isinstance(obj, dict):
            for key in obj:
                obj[key] = self._process_object(obj[key])
        elif isinstance(obj, list):
            for i in range(len(obj)):
                obj[i] = self._process_object(obj[i])
        elif isinstance(obj, str):
            obj = self.get_value(obj)
        return obj

    parameter_pattern = re.compile(r"\{\d{3}\.(?:[a-zA-Z0-9_]+\.?)+\}")

    def get_value(self, s: str):
        """Extract a value from the results of another test.
        Value should be expressed as {[test_number].[key or index].[key or index].[etc]}.
        It points to the test and then the path within the test to the required value.
        """
        if not self.parameter_pattern.match(s):
            return s

        path = s[1:-1].split(".")
        filename = f"{path[0]}-response.json"
        with open(directory / filename, "r") as f:
            content = json.load(f)
        for step in path[1:]:
            if step.isnumeric():
                content = content[int(step)]
            else:
                try:
                    content = content[step]
                except KeyError as e:
                    raise KeyError(
                        f"it looks like '{'.'.join(path[1:])}' doesn't exist in '{filename}'. "
                        f"this usually happens when test case '{path[0]}.json' errored out."
                    ) from e
        return content


if __name__ == "__main__":
    main()
