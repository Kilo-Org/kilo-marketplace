# Projects, feeds and posts

Projects are the root. A project holds feeds, a feed holds posts, and media is listed per project.
Read the project id before anything else.

## Getting a project id

```
call {"operation": "project.v1.ProjectService.ListProjects"}
```

`org_id` is a path parameter here but defaults to the caller's organization, so leave it out. Take
`id` from the result and reuse it for every project-scoped call.

## Operations

| Operation | Params |
|-----------|--------|
| `project.v1.ProjectService.ListProjects` | none |
| `project.v1.ProjectService.GetProject` | `project_id` |
| `feeds.v1.FeedService.ListFeeds` | `project_id`, `pagination.limit`, `pagination.offset` |
| `feeds.v1.FeedService.GetFeed` | `project_id`, `feed_id` |
| `posts.v1.PostService.ListPosts` | `project_id`, `feed_id`, `pagination.limit`, `pagination.offset`, `creator_id` |
| `posts.v1.PostService.GetPost` | `project_id`, `post_id`, `feed_id` |

## Pagination

Page with the flat dotted names, not a nested object:

```
{"args": {"project_id": "...", "pagination.limit": 25, "pagination.offset": 50}}
```

## Duplicate post operations

The same post reads are mounted on several routes, so a search returns four list operations and
three get operations. They take the same parameters and return the same data. The only difference
is which ids sit in the path and which go in the query.

| Variant | Use instead |
|---------|-------------|
| `posts.v1.PostService.ListPosts2`, `ListPosts3`, `ListPosts4` | `posts.v1.PostService.ListPosts`. It already filters by `feed_id` and `creator_id` |
| `posts.v1.PostService.GetPost2`, `GetPost3` | `posts.v1.PostService.GetPost` |

The short names are ambiguous across this group, so always pass the full `operation_id`.
