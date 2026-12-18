CREATE TABLE IF NOT EXISTS buildings (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name varchar(100) NOT NULL UNIQUE,
    address varchar(180) NOT NULL,
    floors integer NOT NULL CHECK (floors > 0)
);

CREATE TABLE IF NOT EXISTS departments (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name varchar(100) NOT NULL UNIQUE,
    head varchar(100) NOT NULL
);

CREATE TABLE IF NOT EXISTS types (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name varchar(100) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS rooms (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    building_id integer NOT NULL REFERENCES buildings(id),
    department_id integer NOT NULL REFERENCES departments(id),
    type_id integer NOT NULL REFERENCES types(id),
    number varchar(20) NOT NULL,
    floor integer NOT NULL CHECK (floor > 0),
    length_m numeric(6,2) NOT NULL CHECK (length_m > 0),
    width_m numeric(6,2) NOT NULL CHECK (width_m > 0),
    height_m numeric(6,2) NOT NULL CHECK (height_m > 0),
    area_m2 numeric GENERATED ALWAYS AS (length_m * width_m) STORED,
    volume_m3 numeric GENERATED ALWAYS AS (length_m * width_m * height_m) STORED,
    UNIQUE(building_id, number)
);
CREATE INDEX IF NOT EXISTS rooms_department_idx ON rooms(department_id);
CREATE INDEX IF NOT EXISTS rooms_type_idx ON rooms(type_id);
