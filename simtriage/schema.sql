create table if not exists night (
    id          bigint generated always as identity primary key,
    started_at  timestamptz not null default now(),
    state       text not null default 'running',
    tests       int not null default 0,
    failed      int not null default 0,
    sims        int not null default 0
);

create table if not exists night_change (
    night_id  bigint not null references night on delete cascade,
    position  int not null,
    change_id text not null,
    title     text not null,
    file      text not null,
    primary key (night_id, position)
);

create table if not exists cause (
    id         bigint generated always as identity primary key,
    night_id   bigint not null references night on delete cascade,
    change_id  text not null,
    title      text not null,
    file       text not null,
    diff       text not null,
    hidden     boolean not null default false,
    state      text not null default 'open' check (state in ('open', 'fixing', 'fixed', 'not a bug')),
    note       text not null default '',
    unique (night_id, change_id)
);

create table if not exists run (
    id         bigint generated always as identity primary key,
    night_id   bigint not null references night on delete cascade,
    cause_id   bigint references cause on delete set null,
    test       text not null,
    seed       int not null,
    result     text not null check (result in ('pass', 'fail', 'lost')),
    signature  text,
    first_error_at int,
    log        text not null default ''
);

create index if not exists run_night on run (night_id, result);
create index if not exists run_cause on run (cause_id, first_error_at) where cause_id is not null;
create index if not exists run_failed on run (id desc) where result <> 'pass';
create index if not exists run_test_failed on run (test, id desc) where result <> 'pass';
create index if not exists run_signature on run (signature, id desc) where signature is not null;
