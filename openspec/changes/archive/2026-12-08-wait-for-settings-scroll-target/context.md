# Settings deep-link timing

A completed query is not proof that React has committed the corresponding card. For example, `/settings#organisation-scim` can open the group, finish its three layout queries, and run the scroll frame while the group still shows its loading placeholder.

Observe only the expanded group's DOM, schedule at most one animation frame at a time, and disconnect after a successful scroll. This avoids perpetual frame polling and leaves unrelated page mutations alone. Query gating still prevents scrolling while preceding content is loading. Closing, unmounting, or changing the target cancels pending work.

There is no static appearance change. Regression tests exercise the delayed target and cancellation paths directly.
