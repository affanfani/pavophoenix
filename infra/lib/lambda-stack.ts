import * as cdk from 'aws-cdk-lib';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import * as path from 'path';

export interface LambdaStackProps extends cdk.StackProps {
  readonly vpc: ec2.Vpc;
}

export class LambdaStack extends cdk.Stack {
  constructor(scope: cdk.Construct, id: string, props: LambdaStackProps) {
    super(scope, id, props);

    // Define Python runtime for the Lambda functions
    const python = lambda.Runtime.PYTHON_3_9;

    // Create an environment variable for the database connection string
    const connectionString = process.env.CONNECTION_STRING;
    const environment = {
      CONNECTION_STRING: connectionString,
    };

    // Create a Lambda function for each of the Lambda functions
    const createUser = new lambda.Function(this, 'createUser', {
      runtime: python,
      handler: 'create_user.main',
      code: lambda.Code.fromAsset(path.join(__dirname, '../lambdas/create_user')),
      environment,
      vpc: props.vpc,
    });

    const getUser = new lambda.Function(this, 'getUser', {
      runtime: python,
      handler: 'get_user.main',
      code: lambda.Code.fromAsset(path.join(__dirname, '../lambdas/get_user')),
      environment,
      vpc: props.vpc,
    });

    // Define other Lambdas similarly
    // ...

  }
}

