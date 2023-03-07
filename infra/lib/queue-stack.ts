import * as cdk from 'aws-cdk-lib';
import * as sqs from 'aws-cdk-lib/aws-sqs';
import * as sns from 'aws-cdk-lib/aws-sns';
import * as subs from 'aws-cdk-lib/aws-sns-subscriptions';
import { Construct } from 'constructs';

interface QueueStackProps extends cdk.StackProps {
  queueNames: string[];
}

export class QueueStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props: QueueStackProps) {
    super(scope, id, props);

    const queues = props.queueNames.map((name) => {
      const queue = new sqs.Queue(this, name, {
        queueName: name,
        visibilityTimeout: cdk.Duration.seconds(30),
      });

      const topic = new sns.Topic(this, `${name}Topic`);
      topic.addSubscription(new subs.SqsSubscription(queue));

      return queue;
    });

    new cdk.CfnOutput(this, 'QueueURLs', {
      value: JSON.stringify(queues.map((queue) => queue.queueUrl)),
    });
  }
}

