-- table names singular
-- every table has an ID or a UID
    -- IDs are numeric, and *only* internal-facing
    -- UIDs are prefaced KSUIDs
        -- varchar(35) allows for
            -- a 7-character alpha prefix (more than enough),
            -- an underscore, and
            -- a 27-character KSUID
-- include table names in column names
    -- it's redundant, but it avoids aliasing in heavily joined queries
    -- it also avoids reserved words like "name"
-- try to make varchars longer than you need
-- in the mapping schema, for partner-specific creds, use jsonb
    -- FinancePro only needs a SearchCode, but this allows for other methods

drop schema if exists reference cascade;
drop schema if exists mapping cascade;
drop schema if exists funnel cascade;

--------------------------------------------------------------------------------------
-- REFERENCE: partners, channels, LOBs, agencies, carriers, intermediaries
--------------------------------------------------------------------------------------

create schema if not exists reference;

-- partners, e.g. Stetson. UIDs prefaced with part_
create table if not exists reference.partner (
      partner_uid   varchar(35)  primary key
    , partner_name  varchar(128) not null
    , partner_creds jsonb
);
create unique index idx_partner_name on reference.partner (partner_name);

-- channels, e.g. Dais. UIDs prefaced with chan_
create table if not exists reference.channel (
      channel_uid  varchar(35)  primary key
    , channel_name varchar(128) not null
);
create unique index idx_channel_name on reference.channel (channel_name);

-- lines of business, e.g. General Liability. UIDs prefaced with lob_
create table if not exists reference.lob (
      lob_uid  varchar(35) primary key
    , lob_name varchar(64) not null
);
create unique index idx_lob_name on reference.lob (lob_name);

-- agencies, e.g. Miller Insurance Agency on 31st Street. UIDs prefaced with agcy_
create table if not exists reference.agency (
      agency_uid         varchar(35)  primary key
    , agency_name        varchar(128) not null
    , addresses          jsonb
    , contact            jsonb
);
-- TODO: consider indexes for this table

-- notes on carriers and intermediaries...
    -- for agencies, we expect to be a real source of truth
    -- here, different partners may have slightly different names, addresses, and contact info for these; see the mapping schema
    -- the carrier and intermediary tables connect those versions together into a single record
    -- names and addresses are for display

-- carriers, e.g. The Hartford. UIDs prefaced with car_
create table if not exists reference.carrier (
      carrier_uid     varchar(35)  primary key
    , carrier_name    varchar(128) not null
    , carrier_address jsonb
);
create unique index idx_carrier_name on reference.carrier (carrier_name);

-- intermediaries: anyone standing between the carrier and the agent. UIDs prefaced with int_
-- e.g. MGAs, wholesalers, or non-retail brokers
create table if not exists reference.intermediary (
      intermediary_uid     varchar(35)  primary key
    , intermediary_name    varchar(128) not null
    , intermediary_address jsonb
);
create unique index idx_intermediary_name on reference.intermediary (intermediary_name);

-- TODO: create a table of insureds. at MVP, no attempt at matching is made

--------------------------------------------------------------------------------------
-- MAPPING: how each partner understands LOBs, agencies, carriers, and intermediaries
--------------------------------------------------------------------------------------

create schema if not exists mapping;

create table if not exists mapping.partner_lob (
      partner_lob_id serial      primary key
    , partner_uid    varchar(35) not null references reference.partner (partner_uid)
    , lob_uid        varchar(35) not null references reference.lob (lob_uid)
    , lob_alias      varchar(64) not null
);
-- TODO: consider indexes for this table
-- TODO: *much later* consider... could some mappings be more complex than a table?

create table if not exists mapping.partner_agency (
      partner_agency_id serial      primary key
    , partner_uid       varchar(35) not null references reference.partner (partner_uid)
    , agency_uid        varchar(35) not null references reference.agency (agency_uid)
    , agency_creds      jsonb
);
-- TODO: consider indexes for this table
-- TODO: *much later* consider... could some mappings be more complex than a table?

create table if not exists mapping.partner_carrier (
      partner_carrier_id serial       primary key
    , partner_uid        varchar(35)  not null references reference.partner (partner_uid)
    , carrier_uid        varchar(35)  not null references reference.carrier (carrier_uid)
    , carrier_name       varchar(128) not null
    , addresses          jsonb
    , contact            jsonb
    , carrier_creds      jsonb
);
-- TODO: consider indexes for this table

create table if not exists mapping.partner_intermediary (
      partner_intermediary_id serial       primary key
    , partner_uid             varchar(35)  not null references reference.partner (partner_uid)
    , intermediary_uid        varchar(35)  not null references reference.intermediary (intermediary_uid)
    , intermediary_name       varchar(128) not null
    , addresses               jsonb
    , contact                 jsonb
    , intermediary_creds      jsonb
);
-- TODO: consider indexes for this table

--------------------------------------------------------------------------------------
-- FUNNEL: policies, applications, and quotes
--------------------------------------------------------------------------------------

create schema if not exists funnel;

-- applications. UID prefaced with app_
create table if not exists funnel.application (
      application_uid  varchar(35) primary key
    , application_type varchar(16) not null -- Commercial or Personal
    , agency_uid       varchar(35) not null references reference.agency (agency_uid)
    , insured          jsonb       not null
    , fees             jsonb -- simple dict; keys are "type" and "amount"
);

-- policies; can have 1+ in an application or quote. UID prefaced with pol_
create table if not exists funnel.policy (
      policy_uid             varchar(35) primary key
    , application_uid        varchar(35) not null references funnel.application (application_uid)
    , carrier_uid            varchar(35) not null references reference.carrier (carrier_uid)
    , policy_number          varchar(64)
    , lob_uid                varchar(35) not null references reference.lob
    , inception_date         date        not null
    -- TODO: do we need or want effective_date? not used in FinancePro
    , expiration_date        date        not null
    , policy_term            smallint    not null default 12
    , policy_term_interval   varchar(16) not null default 'months'
    , premium                money
    , fees                   jsonb -- simple dict; keys are "type" and "amount"
    , minimum_earned_percent decimal
    , has_short_rate_terms   boolean
    , has_filings            boolean
    , external_guid          varchar(64)
);

-- intermediaries: anyone standing between the carrier and the agent, e.g. MGAs, wholesalers, or non-retail brokers
-- can have 0+ per policy
create table if not exists funnel.policy_intermediary (
      policy_intermediary_id serial      primary key
    , policy_uid             varchar(35) not null references funnel.policy (policy_uid)
    , intermediary_uid       varchar(35) not null references reference.intermediary (intermediary_uid)
    , placement              smallint    not null default 1 -- matters! counts from agent: if 1 is the wholesaler, 2 might be the MGA, etc.
);

-- "we asked partner X for a quote on application Y, with Z parameters." UID prefaced with qrq_
-- if we ask the same partner for the same thing on the same application again, we want to update the existing quote
-- so external_quote_id is added to the record the first time we get a quote from the partner
create table if not exists funnel.quote_request (
      quote_request_uid     varchar(35) primary key
    , application_uid       varchar(35) not null references funnel.application (application_uid)
    , partner_uid           varchar(35) not null references reference.partner (partner_uid)
    , request_parameters    jsonb       not null -- just use {} if no parameters, for clarity
    , latest_response_type  varchar(16)          -- "quote", "decline", "error"
    , latest_response       jsonb                -- if quote, include down_payment_amount, financed_amount, installment_amount, installments, first_installment_due, and policies with policy_uid, down_payment_amount, and financed_amount
    , external_quote_id     varchar(64)
    , pfa_url               varchar(256)
);
