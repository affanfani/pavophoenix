To refresh the database see the `README` from `octans` repo.

Then to run the test bank, once the server is running (in a separate tab):

```bash
cd ~/phoenix
source ./env/bin/activate
python tests/benjamin/test.py
```

To verify that the cases ran by checking the dates of the response files:

```bash
ls -al tests/benjamin/cases/
```

To check out the state of the database:

```bash
cd ~/phoenix
source ./env/bin/activate
source .env
python tests/benjamin/dump_db.py
```
