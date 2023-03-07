# Phoenix
## Development Environment
This code was written running Python 3.9 in an Amazon Linux 2 EC2 instance.
If your instance doesn't have Python 3.9, follow [this tutorial](python3-9-amazon-linux-2) to add it.

## Git Repo
Code below may assume this repo lives in the EC2 user's home folder:

```bash
cd
git clone git@github.com:PavoInsuranceSolutions/phoenix.git
cd phoenix
```

## Virtual Environment
We then create and activate a virtual environment and install our dependencies.

`mangum` is only for temporary prototyping,
until we have better production IaC coded up.
See [this simple write-up](fastapi-mangum)
(but note that we're using 3.9, not 3.7).
See also **Temporary Prototype: Pushing to AWS** below.

```bash
virtualenv -p python3.9 env
source ./env/bin/activate
pip install --upgrade pip
pip install fastapi[all] uvicorn
pip install mangum
pip install zeep
```

If you're unaccustomed to virtual environments,
you can easily activate and deactivate them with these commands:

```bash
source ./env/bin/activate
deactivate
```

## Python Formatting
We also use `black` for formatting.
You can do this via VS Code, or run this:

```bash
~/env/bin/python -m pip install -U black
```

## Start the App
The app currently relies on 4 environment variables
to ping our premium finance partner:

- `STETSON_LOGIN`
- `STETSON_KEY`
- `STETSON_NAME`
- `STETSON_EMAIL`

It's recommended you get the `.env` file that defines these,
and place it in your `phoenix` folder.
Then you can set them all by running the first line below.

To start the `fastapi` app, run this from the terminal
(with the virtual environment activated; see above):

```bash
source .env
uvicorn app.main-local:app --reload
```

The intention here is that the only difference between `main.py` and `main-local.py`
is the use of `mangum` for prototype deployment (see below)
and the `dev` staging environment in AWS.

In VS Code, you'll then be prompted to open the app in your browser:

http://127.0.0.1:8000/

That won't actually work; we put nothing at the root endpoint.
Instead, pull up the [Swagger docs](documentation)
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

- Download `phoenix.zip` and upload it to the S3 bucket you created. Click on the object and copy its [object URL](s3-object).
- Navigate to the lambda you created. Click the Code tab. Click Upload from S3, and paste in the URL.
- Remember to set any environment variables you may have changed.

That's it!

[python3-9-amazon-linux-2]: https://tecadmin.net/install-python-3-9-on-amazon-linux/
[fastapi-mangum]: https://www.deadbear.io/simple-serverless-fastapi-with-aws-lambda/#serverless-fastapi-with-aws-lambda
[documentation]: http://127.0.0.1:8000/docs
[s3-object]: https://pavo-fastapi-hello-world.s3.us-west-1.amazonaws.com/phoenix.zip
