import { Stack } from 'aws-cdk-lib';
import { AppStack } from './app-stack';
import { VpcStack } from './vpc-stack';
import { DbStack } from './db-stack';
import { QueueStack } from './queue-stack';
import { LambdaStack } from './lambda-stack';
import { ThirdPartyStack } from './third-party-stack';

const app = new App();

const vpcStack = new VpcStack(app, 'VpcStack');
const dbStack = new DbStack(app, 'DbStack', {
  vpc: vpcStack.vpc,
});
const queueStack = new QueueStack(app, 'QueueStack');
const lambdaStack = new LambdaStack(app, 'LambdaStack', {
  vpc: vpcStack.vpc,
  dbSecret: dbStack.secret,
  quoteQueue: queueStack.quoteQueue,
  financeQueue: queueStack.financeQueue,
  userQueue: queueStack.userQueue,
  agencyQueue: queueStack.agencyQueue,
  thirdPartyTopic: queueStack.thirdPartyTopic,
});
const thirdPartyStack = new ThirdPartyStack(app, 'ThirdPartyStack', {
  thirdPartyTopic: queueStack.thirdPartyTopic,
});

Stack.of(vpcStack).addDependency(thirdPartyStack);
Stack.of(dbStack).addDependency(vpcStack);
Stack.of(queueStack).addDependency(vpcStack);
Stack.of(lambdaStack).addDependency(queueStack);
Stack.of(thirdPartyStack).addDependency(queueStack);

app.synth();

