import * as cdk from 'aws-cdk-lib';
import { CfnOutput, Construct, Duration, Stack } from 'aws-cdk-lib';
import { DatabaseInstance, DatabaseInstanceEngine, PostgresEngineVersion } from 'aws-cdk-lib/aws-rds';
import { IVpc } from 'aws-cdk-lib/aws-ec2';
import { Secret } from 'aws-cdk-lib/aws-secretsmanager';
import { SecretRotation } from 'aws-cdk-lib/aws-secretsmanager-rotations';

interface DBStackProps extends cdk.StackProps {
  vpc: IVpc;
  dbSecret: Secret;
}

export class DBStack extends Stack {
  constructor(scope: Construct, id: string, props: DBStackProps) {
    super(scope, id, props);

    const { vpc, dbSecret } = props;

    const db = new DatabaseInstance(this, 'DB', {
      engine: DatabaseInstanceEngine.postgres({
        version: PostgresEngineVersion.VER_12_5,
      }),
      vpc,
      instanceIdentifier: 'app-db-instance',
      instanceType: new cdk.CfnParameter(this, 'DBInstanceType', {
        type: 'String',
        default: 'db.t3.micro',
        allowedValues: [
          'db.t3.micro',
          'db.t3.small',
          'db.t3.medium',
        ],
      }).valueAsString,
      allocatedStorage: new cdk.CfnParameter(this, 'DBStorage', {
        type: 'Number',
        default: 20,
        max: 100,
        min: 20,
      }).valueAsNumber,
      autoMinorVersionUpgrade: true,
      backupRetention: Duration.days(7),
      deletionProtection: false,
      multiAz: false,
      masterUsername: 'appuser',
      credentials: {
        username: 'appuser',
        password: dbSecret.secretValue,
      },
    });

    new CfnOutput(this, 'DatabaseEndpoint', {
      value: db.instanceEndpoint.hostname,
    });

    new SecretRotation(this, 'Rotation', {
      secret: dbSecret,
      application: {
        applicationName: 'AppSecrets',
        resourceEnvironment: 'non-prod',
        resourceName: 'AppDatabase',
      },
      vpc,
      vpcSubnets: {
        subnetType: 'Private',
      },
      automaticallyAfter: Duration.days(30),
    });
  }
}

