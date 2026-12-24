function [idx, centres] = kmeans(X, K)
%kmeans - The toolbox kmeans, started from seeds whose draws are on the tape.
%
%   The toolbox seeds with k-means++ from its own stream, which cannot be recorded. The same rule
%   is written here with recorded draws, and the toolbox does everything after it.
global TOOLBOX_KMEANS
n = size(X, 1);
seeds = zeros(K, 1);
seeds(1) = randi(n);
nearest = sum((X - X(seeds(1), :)).^2, 2);
for j = 2 : K
    reach = cumsum(nearest);
    if reach(end) == 0
        seeds(j) = randi(n);
    else
        chosen = find(reach > rand * reach(end), 1);
        if isempty(chosen), chosen = n; end
        seeds(j) = chosen;
    end
    nearest = min(nearest, sum((X - X(seeds(j), :)).^2, 2));
end
[idx, centres] = TOOLBOX_KMEANS(X, K, 'Start', X(seeds, :));
end
