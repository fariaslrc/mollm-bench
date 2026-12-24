classdef TapeProblem < PROBLEM
%TapeProblem - Four objectives and three limits on the scales of this suite, with every call taped.
%
%   With parameter {true} the points are snapped to twelve fixed ones, so that proposals repeat
%   and objectives tie, as they do on a measured set. A second value names the objectives that
%   are the same everywhere, as the cost is when nothing is charged.
    methods
        function Setting(obj)
            obj.M = 4;
            obj.D = 9;
            obj.lower = zeros(1, obj.D);
            obj.upper = ones(1, obj.D);
            obj.encoding = ones(1, obj.D);
        end
        function PopDec = CalDec(obj, PopDec)
            tape('ask', PopDec);
            if ~isempty(obj.parameter) && obj.parameter{1}
                [i, j] = ndgrid(1:12, 1:obj.D);
                catalogue = mod(i .* (2*j + 1), 13) / 12;
                [~, at] = min(pdist2(PopDec, catalogue), [], 2);
                PopDec = round(catalogue(at, :), 6);
                tape('decision', PopDec);
            end
        end
        function PopObj = CalObj(obj, X)
            rest = sum((X(:, 5:9) - 0.5).^2, 2);
            PopObj = round([ ...
                0.1 + 0.6*abs(X(:,1) - 0.3) + 0.3*(1 - X(:,2)) + 0.2*rest, ...
                0.01 + 0.8*X(:,2).*(1 + X(:,3)) + 0.05*rest, ...
                0.5 + 5*X(:,2).^2 + 3*X(:,3) + 2*rest, ...
                0.3*(1 - X(:,4)).*(1 + X(:,1)) + 0.1*rest], 6);
            if numel(obj.parameter) > 1
                PopObj(:, obj.parameter{2}) = 0;
            end
            tape('objectives', PopObj);
        end
        function PopCon = CalCon(obj, X)
            rest = sum((X(:, 5:9) - 0.5).^2, 2);
            PopCon = round([5*X(:,2).^2 + 3*X(:,3) + 2*rest - 4, ...
                0.05*X(:,1) + 0.1*rest - 0.06, zeros(size(X, 1), 1)], 6);
            tape('constraints', PopCon);
        end
    end
end
