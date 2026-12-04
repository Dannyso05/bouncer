# How database indexes actually work

Most developers learn early that adding an index makes queries faster, but fewer can explain why. An index is a separate data structure, usually a B-tree, that keeps a sorted copy of one or more columns along with pointers back to the full rows. When a query filters on an indexed column, the database walks down the tree in a handful of steps instead of scanning every row.

The trade-off is write cost. Every insert, update or delete has to keep each index in sync, so a table with ten indexes pays for ten extra writes. This is why heavily written tables, such as event logs, often carry only a primary key and one or two carefully chosen secondary indexes.

Composite indexes add another wrinkle. An index on (country, city) helps a query that filters on country alone, or on both, but not one that filters only on city. The order of columns matters because the tree is sorted by the first column, then by the second within each value of the first.

Finally, remember that the query planner decides whether to use an index at all. If a filter matches most of the table, a sequential scan can be cheaper than thousands of random lookups, and the planner will choose it. Reading the output of EXPLAIN is the fastest way to see what is really happening.
