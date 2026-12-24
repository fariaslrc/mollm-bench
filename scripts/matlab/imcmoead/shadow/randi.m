function r = randi(varargin)
%randi - The builtin, recorded.
r = builtin('randi', varargin{:});
tape('index', r);
end
