function record_tape(platemo, gpml, output, cases, groupings)
%record_tape - Run the published IM-C-MOEA/D, unmodified, and write down everything it did.
%
%   platemo  folder with the PlatEMO files the method needs, as published
%   gpml     folder of gpml-matlab-v3.4, which PlatEMO ships with the method
%   output   the JSON file that tests/test_imcmoead.py replays
%   cases    optional, other runs to record, one per row: name, population asked for, clusters,
%            evaluations, whether points are snapped to a catalogue, and seed; a case named
%            'free' has a cost of zero everywhere
%   groupings  optional, the seeds of the calls of kmeans to record on their own
%
%   Nothing of PlatEMO is copied into this repository: see docs/adr/0041-porte-do-im-c-moead.md.
global TOOLBOX_KMEANS
here = fileparts(mfilename('fullpath'));
addpath(genpath(platemo));
addpath(genpath(gpml));
addpath(here);
TOOLBOX_KMEANS = @kmeans;
assert(contains(which('kmeans'), 'toolbox'), 'kmeans has to be the one of the toolbox');
warning('off', 'MATLAB:dispatcher:nameConflict');

if nargin < 5
    groupings = [1:20, 31, 289, 319, 563, 877]; % the last five have a tie that decides
end
if nargin < 4
    cases = {
        'model',      35,  3, 140, false, 1
        'study',      20,  2, 200, false, 2
        'defaults',   20, 10,  60, false, 3
        'catalogue',  20,  4, 120, true,  4
        'two_layers', 30,  2,  84, false, 5
        'free',       20,  2,  60, true,  6};
end

file = fopen(output, 'w');
fprintf(file, '{"platemo": "d0427d9f294ab40aef3860ff89ac1a255405636f",\n"matlab": "%s",\n"cases": [\n', version);
for c = 1 : size(cases, 1)
    [name, N, K, maxFE, snapped, seed] = cases{c, :};
    rng(seed);
    tape('reset');
    parameter = {snapped};
    if strcmp(name, 'free'), parameter = {snapped, 2}; end
    problem = TapeProblem('N', N, 'maxFE', maxFE, 'parameter', parameter);
    algorithm = IMCMOEAD('parameter', {K}, 'outputFcn', @(varargin) []);
    addpath(fullfile(here, 'shadow'));
    try
        algorithm.Solve(problem);
    catch failure
        rmpath(fullfile(here, 'shadow'));
        rethrow(failure);
    end
    rmpath(fullfile(here, 'shadow'));
    final = algorithm.result{end};
    fprintf('%s: population %d, %d evaluations, %d entries\n', name, problem.N, problem.FE, numel(tape('read')));

    if c > 1, fprintf(file, ',\n'); end
    fprintf(file, '{"name": "%s", "asked": %d, "population": %d, "clusters": %d,\n"tape": [\n', name, N, problem.N, K);
    entries = tape('read');
    for e = 1 : numel(entries)
        if e > 1, fprintf(file, ',\n'); end
        write_entry(file, entries{e}{1}, entries{e}{2});
    end
    fprintf(file, '],\n"final": ');
    write_rows(file, final.decs);
    fprintf(file, '}');
end
fprintf(file, '],\n"neighbours": {');
sizes = [20, 35, 56, 84, 120];
for i = 1 : numel(sizes)
    if i > 1, fprintf(file, ',\n'); end
    [~, B] = sort(pdist2(UniformPoint(sizes(i), 4), UniformPoint(sizes(i), 4)), 2);
    fprintf(file, '"%d": ', sizes(i));
    write_rows(file, B(:, 1:ceil(sizes(i)/10)));
end
fprintf(file, '},\n"groupings": [\n');
addpath(fullfile(here, 'shadow'));
for i = 1 : numel(groupings)
    if i > 1, fprintf(file, ',\n'); end
    write_grouping(file, groupings(i));
end
rmpath(fullfile(here, 'shadow'));
fprintf(file, '],\n"emptied": [\n');
% Rare starts, found by search, where a group loses all its members on the way.
starts = jsondecode(fileread(fullfile(here, 'emptied.json')));
for i = 1 : numel(starts)
    if i > 1, fprintf(file, ',\n'); end
    points = starts(i).points;
    labels = TOOLBOX_KMEANS(points, numel(starts(i).seeds), 'Start', points(starts(i).seeds, :));
    fprintf(file, '{"points": ');
    write_rows(file, points);
    fprintf(file, ', "seeds": ');
    write_row(file, starts(i).seeds');
    fprintf(file, ', "labels": ');
    write_row(file, labels');
    fprintf(file, '}');
end
fprintf(file, ']}\n');
fclose(file);
end

function write_grouping(file, seed)
%write_grouping - One call of kmeans on a coarse grid, where points repeat and distances tie.
rng(seed);
points = builtin('randi', [0, 4], 8 + mod(seed, 9), 1 + mod(seed, 2));
groups = 2 + mod(seed, 7);
tape('reset');
labels = kmeans(points, groups);
fprintf(file, '{"seed": %d, "groups": %d, "points": ', seed, groups);
write_rows(file, points);
fprintf(file, ', "tape": [');
entries = tape('read');
for e = 1 : numel(entries)
    if e > 1, fprintf(file, ', '); end
    write_entry(file, entries{e}{1}, entries{e}{2});
end
fprintf(file, '], "labels": ');
write_row(file, labels');
fprintf(file, '}');
end

function write_entry(file, kind, values)
fprintf(file, '["%s", ', kind);
if ismember(kind, {'ask', 'decision', 'objectives', 'constraints'})
    write_rows(file, values);
else
    write_row(file, values(:)');
end
fprintf(file, ']');
end

function write_rows(file, matrix)
fprintf(file, '[');
for r = 1 : size(matrix, 1)
    if r > 1, fprintf(file, ', '); end
    write_row(file, matrix(r, :));
end
fprintf(file, ']');
end

function write_row(file, row)
fprintf(file, '[%s]', strjoin(compose('%.12g', row), ', '));
end
