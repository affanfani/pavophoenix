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
cd
source ./phoenix/env/bin/activate
source ./phoenix/.env
python -m phoenix.tests.benjamin.dump_db
```

This avoids errors about trying to do relative imports outside of a package.
