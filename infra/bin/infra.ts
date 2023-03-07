#!/usr/bin/env node
import 'source-map-support/register';
import * as cdk from '@aws-cdk/core';
import { AppStack } from '../lib/app-stack';
import { VpcStack } from '../lib/vpc-stack';
import { DbStack } from '../lib/db-stack';
import { QueueStack } from '../lib/queue-stack';
import { LambdaStack } from '../lib/lambda-stack';
import { ThirdPartyStack } from '../lib/third-party-stack';

const app = new cdk.App();

// You can customize the stack names below
new VpcStack(app, 'VpcStack');
new DbStack(app, 'DbStack');
new QueueStack(app, 'QueueStack');
new LambdaStack(app, 'LambdaStack');
new ThirdPartyStack(app, 'ThirdPartyStack');
new AppStack(app, 'AppStack');

app.synth();

