# Vocabulary

Status: draft

The universal language of this toolkit. Every term is defined
once, here. Specs use these terms and no system or tool names.
The list grows one term at a time, when a real spec first needs
the term.

| Term | Definition |
|---|---|
| Source | Where input data comes from, described by what it is, not by the tool that provides it |
| Event | One recorded action or outcome, with a type, an actor and a timestamp |
| Event stream | Events arriving continuously, in arrival order, rather than in files |
| Raw storage | Storage that keeps data exactly as it arrived, before any change |
| Raw table | The table form of raw storage: one row per event as received |
| Table | Data arranged in named columns and rows, queryable as a unit |
| Partition | A physical split of a table by a column value, usually date, so work touches only the parts it needs |
| Validation | Checking incoming data against stated rules and setting aside what fails |
| Deduplication | Removing repeated records by a stated key, keeping one according to a stated rule |
| Denormalization | Combining related data onto one row so readers need no joins: enriching a row with attributes from reference data, or collecting a row's related events onto it as a list |
| Aggregation | Reducing many rows to summary rows by grouping and counting or summing |
| Metric | A named, defined measure computed from data, such as open rate |
| Schedule | When a job runs, stated as a rule (daily, hourly), not a tool setting |
| Rerun | Running the same job again for the same period |
| Guarantee | A statement that is always true when a spec runs correctly |
| Eval | A runnable check: a name, a fixture input, an action, and the expected result with its pass rule |
| Mapping | The table that states what each universal term is on one target system |
| Target system | The system an implementation is built for: a cloud, or a platform that runs on a cloud |
| Service identity | The identity a job runs as, which its permissions attach to |
| Access rule | Who or what may read or write a table, and at what level |
| Publish | Making a finished table available to its consumers in their tool |
| Touchpoint | One recorded contact between a person and a channel: a campaign send, an email open, a web visit, an in-game prompt |
| Identity key | The shared value that identifies the same person across two data sets, used to join them |
| Attribution | The defined rule that assigns a revenue event's amount to the touchpoints that preceded it |
| Journey | One outcome together with the touchpoints that preceded it for the same person, in time order |
