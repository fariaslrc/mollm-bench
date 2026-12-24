function r = randn(varargin)
%randn - The builtin, rounded to six decimals so the tape is short, and recorded.
r = round(builtin('randn', varargin{:}), 6);
tape('normal', r);
end
