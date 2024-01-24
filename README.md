# Phoenix
TODO: Remove all mentions of `libpostal`!
We have removed it from the code base.

## Current State Notes
The code in its current state continues to need significant refactoring.
We've been learning a lot our first time through!
See our [ongoing orientation document][orientation] in Google Docs.

For ongoing progress (partial; it doesn't cover everything),
see our [status sheet][pavo-status], also in Google Drive.

## Some Design Notes
(For practical notes on setting up your environment, etc., skip this section and come back later.
This is in progress anyway, just some notes off the top of my head.)

- We're using a Python 3.9 runtime environment, with a virtual environment for development and dependency management.
- We use black for formatting, and git/GitHub for version control.
- We're using FastAPI to easily handle REST API I/O.
- FastAPI sketches up its own automatic documentation, but we're not using that.
  For many reasons, we keep our own docs at [openapi.yml](./openapi.yml).
  Currently those docs are hosted on SwaggerHub; in the future we may host our own.
- FastAPI uses pydantic under the hood to declare objects/schemas, so we make use of that liberally.
- We use libpostal to create canonical representations of addresses, for later string matching.
- We use postgres on RDS for our production DB, and psycopg3 as the driver to connect to it.
- We have sortable, Stripe-like IDs using Segment's KSUIDs, inspired by [this article][stripe-ksuids].

I went with **psycopg3** because it offers fine-grained control over what exactly we're doing with the DB.
SQLAlchemy was tempting, and it validated the idea of pairing DB R/W code with object initialization.
To its credit, SQLAlchemy abstracts away a lot of boilerplate logic.
But we may need to tinker with exactly that logic, and I wanted to leave that door open.

The various **pydantic data models** in [`models.py`](app/utils/models.py) and [`address.py`](app/utils/address.py) are a bit annoying,
and will likely bear reworking a few times before we go live.
But we're working out exactly what we want to receive and exactly what we want to return with each call.
All of this, along with the documentation, is tightly coupled in FastAPI.
(In this case, I'm taking the abstraction, because APIs aren't something I care to fiddle with.)

## Use
### Database Setup
To (re-)create and populate the database this repo runs on,
please see the `octans` repo of this same organization.

### Run the App
Otherwise, when you start things up in your development environment you'll want to run these lines:

```bash
cd ~/phoenix
source ./env/bin/activate
source .env
uvicorn app.main:app --reload
```

If by chance you get an error like this—

```
[Errno 98] Address already in use
```

—follow [this valuable advice][kill-uvicorn].
Deactivate the environment and search for any straggling Python processes:

```bash
deactivate
ps -fA | grep python
```

The first column of numbers that comes back is the IDs of Python processes.
Pick one and try this:

```bash
kill -9 12345
```

Or per Mukesh, that's to kill with a knife.
To kill with a missile:

```bash
kill -15 12345
```

(…where 12345 is the process ID.)

Wash, rinse, and repeat as needed.
Then run the 4 lines above again (or at leaset lines 2 and 4).

To stop the app, type control-C.

To format all the Python files in the repo, run

```bash
black .
```

## Development Environment
### EC2, Amazon Linux 2, Python 3.9
This code was written running Python 3.9 in an Amazon Linux 2 EC2 instance.
If your instance doesn't have Python 3.9, follow [this tutorial][python3-9-amazon-linux-2] to add it.

Be sure the EC2 instance has at least 4GB of memory for the sake of `libpostal` (see below).
(The `t2.medium` size will do for this.)
Using an EFS volume will ensure you have enough storage for the data files, but you also need RAM.
And it's mildly annoying to change the instance size later.

### Mounting an EFS Volume
We're also using `libpostal` for address standardization.
`libpostal` takes a couple gigs of space, so we're using an AWS elastic filesystem (EFS) for it.

For a simple prototype dev environment, first set up the EFS volume from the AWS console.
Then follow the steps in [this StackOverflow answer][so-efs-security] to set up the appropriate security groups.

When it says to "select your EFS and choose Manage File System Access,"
you'll now find that by going to **Network > Manage**.
And when you finish setting those up, click "Attach" at the top
and copy the bottom `sudo mount` command there (the one labeled "using the NFT client").

The [AWS documentation][aws-efs-docs] walks through the rest of the EFS-EC2 setup with just 2 changes:

- Here we've used `~/efs` instead of `~/efs-mount-point`
- When you get to the statement that begins `sudo mount`,
  copy-paste what you saved from the security settings step above,
  only changing the `efs` at the end to wherever you're mounting the filesystem
  (in our case, `~/efs`).

The mounting should happen within seconds;
if it doesn't, you'll probably get a timeout error.

We have not even set up the `fstab` file to mount the volume automatically on reboot.
So for convenience for now, here are the lines to run after a reboot:

```bash
sudo mount -t nfs4 -o nfsvers=4.1,rsize=1048576,wsize=1048576,hard,timeo=600,retrans=2,noresvport fs-087879a8148be4e6b.efs.us-west-1.amazonaws.com:/ ~/efs
cd efs
sudo chmod go+rw .
```

### libpostal
As mentioned above, we use `libpostal` for address standardization.
We **don't yet have an easy way to set this up in production**.
For now, in the dev environment, we followed the instructions below
from the [pypostal README][pypostal-readme].
Note that we set `datadir` to a subdirectory of where we mounted our EFS volume above.

```bash
cd
mkdir efs/data
sudo yum install curl autoconf automake libtool python-devel pkgconfig
git clone https://github.com/openvenues/libpostal
cd libpostal
./bootstrap.sh
./configure --datadir=/home/ec2-user/efs/data
make
sudo make install
sudo ldconfig
```

The `make` step can take quite some time
and have a lot of notes (turquoise) and warnings (pink).
That's still fine.
If you have any false starts, I recommend trying `make distclean`
and starting back at the `./bootstrap.sh` step above.
(This helpful suggestion came from a [GitHub issue][make-distclean].)

### DB Access
We use Amazon RDS for PostgreSQL.
It's easy enough to set up an instance of this in the AWS console.
Then connect it to your EC2 development instance:

- Click on the database you created > Actions > Set up EC2 connection
- Choose your EC2 instance and hit Continue
- Click to confirm and set up

AWS seems to have pretty thorough [documentation for it][rds-postgres-docs].

## Git Repo
Code below may assume this repo lives in the EC2 user's home folder:

```bash
cd
git clone git@github.com:PavoInsuranceSolutions/phoenix.git
cd phoenix
```

Then you'll want to set up the pre-commit hook
to run Python black (see above) every time you make changes to the code base.
Again this is run from within the `phoenix` folder.

```bash
cp .pre-commit .git/hooks/pre-commit
chmod +x .git/hooks/pre-commit
```

## Virtual Environment
We then create and activate a virtual environment and install our dependencies.

`mangum` is only for temporary prototyping,
until we have better production IaC coded up.
See [this simple write-up][fastapi-mangum]
(but note that we're using 3.9, not 3.7).
See also **Temporary Prototype: Pushing to AWS** below.

```bash
virtualenv -p python3.9 env
source ./env/bin/activate
pip install --upgrade pip
pip install fastapi[all] uvicorn
pip install mangum
pip install zeep
pip install postal
pip install svix-ksuid
pip install psycopg[binary]
pip install psycopg[pool]
pip install pytest
pip install aws-lambda-powertools[aws-sdk]
pip install aws_xray_sdk
pip install aiohttp
pip install signnow_python_sdk
pip install bcrypt
```

If you're unaccustomed to virtual environments,
you can easily activate and deactivate them with these commands:

```bash
source ./env/bin/activate
deactivate
```

There is also a [`requirements.txt`](requirements.txt), created by running

```bash
pip freeze >> requirements.txt
```

while in the virtual environment.

**To update that file**, use a single `>` instead.

```bash
pip freeze > requirements.txt
```

To use it to install the required packages for your virtual environment, run

```bash
pip install -r requirements.txt
```

## Python Formatting
We also use `black` for formatting.
You can do this via VS Code, or run this:

```bash
~/env/bin/python -m pip install -U black
```

## Files Not in the Repo
### .env
The code currently relies on a `.env` file that looks like this:

```
export ENV='LOCAL'
export PYTHONPATH=$PYTHONPATH:.

export DB_USER='(REDACTED)'
export DB_PASSWORD='(REDACTED)'
export DB_HOST='(REDACTED)'

export UTILITIES_SIGNNOW_CLIENT_ID="(REDACTED)"
export UTILITIES_SIGNNOW_CLIENT_SECRET="(REDACTED)"
export UTILITIES_SIGNNOW_ENVIRONMENT="production"
export UTILITIES_SIGNNOW_USERNAME="(REDACTED)"
export UTILITIES_SIGNNOW_PASSWORD="(REDACTED)"

export PROVIDERS_STETSON_INITIAL_TEST_KEY='(REDACTED)'
export PROVIDERS_STETSON_INITIAL_TEST_LOGIN_NAME='(REDACTED)'
export PROVIDERS_STETSON_INITIAL_TEST_LOGIN_PASSWORD='(REDACTED)'

export PROVIDERS_CAPITAL_INITIAL_TEST_KEY='(REDACTED)'
export PROVIDERS_CAPITAL_INITIAL_TEST_LOGIN_NAME='(REDACTED)'
export PROVIDERS_CAPITAL_INITIAL_TEST_SITE_ID=(REDACTED)

export PROVIDERS_AGILE_INITIAL_TEST_KEY='(REDACTED)'
export PROVIDERS_AGILE_INITIAL_TEST_LOGIN_NAME='(REDACTED)'
```

Be sure to use single quotes, not double,
to avoid hassles with reserved characters.

Pro tip: To _unset_ a variable, for example the database user,
use `unset DB_USER` from the terminal.

It has database connection info, provider credentials,
and a few occasional elements like alternative credentials
and sample contact info.

It's recommended you get the `.env` file that defines these,
and place it in your `phoenix` folder.

## Start the App
Set all the environment variables you need by running the first line below.
Create the database from scratch by running the second.

To start the `fastapi` app, run this from the terminal
(with the virtual environment activated; see above):

```bash
source .env
uvicorn app.main:app --reload
```

In VS Code, you'll then be prompted to open the app in your browser:

http://127.0.0.1:8000/

That won't actually work; we put nothing at the root endpoint.
Instead, pull up the [Swagger docs][documentation]
and work from there.

To stop the server in EC2, press Control+C.

## Temporary Prototype: Pushing to AWS
### Zip Folder
For now, to push to AWS, run these lines
(assuming you're currently in an the active virtual environment):

```bash
deactivate
rm -f phoenix.zip
cd env/lib/python3.9/site-packages
zip -r9 ../../../../phoenix.zip .
cd ../../../..
zip -g phoenix.zip -r app
```

Before that last line, consider making a copy of just the phoenix environment files:

```bash
cp phoenix.zip phoenix-env.zip
```

### First Time
To push this prototype into production the first time:

- Download `phoenix.zip` and upload it to an S3 bucket. Click on the object and copy its object URL.
- Create a lambda with a Python 3.9 runtime environment.
- On the Code tab, click to upload from S3, and paste in the URL.
- Under Runtime Settings, click Edit, and change `lambda_function.lambda_handler` to `app.main.handler`.

To set any environment variables:

- From the lambda in AWS, go to the Configuration tab, and to Environment variables along the left. Click Edit.
- Add the environment variables from `.env` (not included here, for obvious reasons), and click Save.

To test:

- Go to the Test tab.
- Change the Template drop-down to API Gateway AWS Proxy.
- Set the `path` to `"/api/v1/hello"` and the `httpMethod` to `"GET"`.
- Save and test.

To put up an API Gateway (prototype):

- Navigate to API Gateway in the console.
- There are 2 "REST API" options. Click Build on the one that doesn't mention a VPC.
- Click New API (not Example API), give it a name and click Create API.
- You should be looking at the Resources tab now. Click Create Method from the Actions dropdown.
- Select "ANY" from the dropdown that comes up, and click the check mark.
- Check "use Lambda Proxy Integration," enter `pavo` as the function name, and click Save.
- Click OK when it prompts for permissions.

You'll also need a proxy for anything other than the root `/`.

- From the Resources tab again, select Create Resource from the Actions dropdown.
- Check Configure as proxy, keep all other defaults, and click Save.
- Add Lambda Function name again (`pavo`), leave everything else as default, and click Save.
- Click OK when it prompts for permissions.

To deploy the prototype:

- Select Deploy API from the Actions dropdown.
- Select New Stage from the Deployment Stage dropdown (unless you've already created a stage).
- Name the stage `dev` to match the `root_path` in `main.py`, and click Deploy.

Then follow the "Invoke URL" (plus `/docs`) to see it in action:

https://cy6hubbtef.execute-api.us-west-1.amazonaws.com/dev/docs

## Testing
### ⚠️ Under Construction ⚠️
We're currently using [pytest][pytest] for testing.
To run the tests, run this from the terminal:

```bash
pytest
```

### So you want to add a new test
1. Create a new file in the `tests` directory.
2. Make sure to mirror the directory structure of the `app` directory as closely as possible.
3. Import the relevant modules from `app` and `pytest`.
4. Write your tests.
5. Run `pytest` to make sure they pass.
6. Break things and get angry
7. Fix things and feel better

### Later Edits
If you haven't made any changes to the environment,
and you have a zip folder of just the phoenix environment from before (see above),
you can get away with a quicker zip step.
From the terminal within the `phoenix` directory:

```bash
rm -f phoenix.zip
cp phoenix-env.zip phoenix.zip
zip -g phoenix.zip -r app
```

Then to deploy changes manually:

- Download `phoenix.zip` and upload it to the S3 bucket you created. Click on the object and copy its [object URL][s3-object].
- Navigate to the lambda you created. Click the Code tab. Click Upload from S3, and paste in the URL.
- Remember to set any environment variables you may have changed.

That's it!

[python3-9-amazon-linux-2]: https://tecadmin.net/install-python-3-9-on-amazon-linux/
[fastapi-mangum]: https://www.deadbear.io/simple-serverless-fastapi-with-aws-lambda/#serverless-fastapi-with-aws-lambda
[documentation]: http://127.0.0.1:8000/docs
[s3-object]: https://pavo-fastapi-hello-world.s3.us-west-1.amazonaws.com/phoenix.zip
[so-efs-security]: https://stackoverflow.com/a/43926710
[aws-efs-docs]: https://docs.aws.amazon.com/efs/latest/ug/wt1-test.html
[pypostal-readme]: https://github.com/openvenues/pypostal
[make-distclean]: https://github.com/openvenues/libpostal/issues/447#issuecomment-580782009
[rds-postgres-docs]: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_PostgreSQL.html
[stripe-ksuids]: https://clerk.com/blog/generating-sortable-stripe-like-ids-with-segment-ksuids
[kill-uvicorn]: https://stackoverflow.com/a/37791675
[orientation]: https://docs.google.com/document/d/1jv9x-J48mddMA7nBmjByiCzL_OdW3HAsLCJGJIEFNEg/edit?usp=sharing
[pavo-status]: https://docs.google.com/spreadsheets/d/1P8ijk8mpqsXl53AutKFyZ-WcEjcNZ2OyzwxBdUEMTvU/edit?usp=sharing
