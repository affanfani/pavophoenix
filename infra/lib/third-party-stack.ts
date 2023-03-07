import * as cdk from 'aws-cdk-lib';
import * as sns from 'aws-cdk-lib/aws-sns';
import * as subs from 'aws-cdk-lib/aws-sns-subscriptions';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import * as apigateway from 'aws-cdk-lib/aws-apigateway';
import { Stack, StackProps, Duration } from 'aws-cdk-lib';
import * as iam from 'aws-cdk-lib/aws-iam';

export class ThirdPartyStack extends Stack {
  constructor(scope: cdk.Construct, id: string, props?: StackProps) {
    super(scope, id, props);

    const myTopic = new sns.Topic(this, 'MyTopic');

    const lambdaFunction = new lambda.Function(this, 'MyLambdaFunction', {
      runtime: lambda.Runtime.PYTHON_3_9,
      code: lambda.Code.fromAsset('../lambdas/third_party'),
      handler: 'main.handler',
      timeout: Duration.seconds(10),
      memorySize: 128,
      environment: {
        TOPIC_ARN: myTopic.topicArn,
      },
    });

    myTopic.addSubscription(new subs.LambdaSubscription(lambdaFunction));

    const api = new apigateway.RestApi(this, 'my-api', {
      restApiName: 'My API',
      description: 'This is my API',
      endpointTypes: [apigateway.EndpointType.REGIONAL],
    });

    const iamRole = new iam.Role(this, 'ApiGatewayToLambdaRole', {
      assumedBy: new iam.ServicePrincipal('apigateway.amazonaws.com'),
    });

    lambdaFunction.grantInvoke(iamRole);

    const integration = new apigateway.LambdaIntegration(lambdaFunction);

    const apiResource = api.root.addResource('third-party');
    apiResource.addMethod('POST', integration, {
      authorizationType: apigateway.AuthorizationType.NONE,
    });
  }
}

