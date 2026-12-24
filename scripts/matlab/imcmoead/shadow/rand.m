function r = rand(varargin)
%rand - The builtin, rounded to six decimals so the tape is short, and recorded.
r = round(builtin('rand', varargin{:}), 6);
tape('uniform', r);
end
