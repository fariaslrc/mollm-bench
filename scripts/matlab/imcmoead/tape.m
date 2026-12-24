function out = tape(kind, values)
%tape - The record of one run: every random draw, every proposal and every answer, in order.
%
%   tape('reset') empties it, tape('read') returns it, tape(kind, values) appends one entry.
persistent entries
out = [];
switch kind
    case 'reset'
        entries = {};
    case 'read'
        out = entries;
    otherwise
        entries{end+1} = {kind, values};
end
end
