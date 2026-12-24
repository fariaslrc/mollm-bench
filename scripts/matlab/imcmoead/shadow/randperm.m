function p = randperm(varargin)
%randperm - The builtin, recorded, except for the shuffle that changes nothing.
%
%   globalReplacement shuffles the neighbourhood and then replaces every member that matches, so
%   the order of the shuffle has no effect on the result and is left out of the tape.
p = builtin('randperm', varargin{:});
caller = dbstack(1);
if isempty(caller) || ~strcmp(caller(1).name, 'globalReplacement')
    tape('sample', p);
end
end
