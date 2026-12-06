# Usage

Meme Atlas supports public browsing plus authenticated member and moderator workflows.

## Public section

Anonymous visitors can:

- Browse the meme slideshow.
- Sort memes by newest or top rating.
- Open meme, category, tag, collection, and profile details.
- Search memes, categories, tags, and collections.
- Read custom 404 and 500 pages.
- View the About page.

## Accounts

Register with a unique username, unique email address, optional display name, and password. Successful registration creates a `Member` account and redirects to login.

The profile menu provides:

- Dashboard.
- Public profile.
- Profile editing.
- POST-only, CSRF-protected logout.

Members can edit their own email, display name, biography, and avatar. Username remains disabled in the profile form.

## Dashboard

The authenticated dashboard shows only the current user's:

- Meme count.
- Collection count.
- Comment count.
- Recent memes.
- Recent collections.

Empty states link to the corresponding creation page.

## Categories and tags

1. Open **Categories**.

   ![Create a category](images/create-category.png)

2. Create a unique category.
3. Open **Tags**.

   ![Create a tag](images/create-tag.png)

4. Create a unique tag.

Sign in before creating a category or tag. Delete links appear only for users with `catalog.delete_category` or `catalog.delete_tag`. A category cannot be deleted while it still owns memes. Category and tag detail pages display paginated related memes.

## Memes

1. Sign in and select **Create a meme**.

   ![Create a meme](images/create-meme.png)

2. Upload a valid image no larger than 5 MB.
3. Enter a unique title.
4. Select a category.
5. Select no more than five tags.

The server assigns the authenticated user as owner. Owners and staff can edit or delete the meme. Other authenticated users receive 403 for direct owner-only requests, and anonymous users are redirected to login.

All deletion flows use confirmation forms.

### Image processing

After upload, Celery generates a maximum 640×640 JPEG thumbnail. Processing states are:

- `pending`
- `processing`
- `ready`
- `failed`

Cards and the slideshow use the thumbnail when available and fall back to the original image. Meme detail pages retain the original full image. Later slideshow images use browser lazy loading.

## Voting

Meme details provide upvote and downvote controls:

- Voting requires authentication.
- Each member has one stored vote per meme.
- Changing direction updates the existing vote.
- The rating is recalculated from persistent vote records.
- The selected choice is exposed accessibly.

## Comments

Authenticated members can comment on memes. Authors and staff can edit or delete comments. Deletion requires confirmation, and comment bodies are validated.

## Collections

1. Open **Collections**.
2. Select **Create a collection**.

   ![Create a collection](images/create-collection.png)

3. Enter a title and optional description.
4. Select up to 20 memes.

Only the owner or staff can update or delete a collection. Deleting a collection does not delete its memes.

## Search and slideshow

Search covers:

- Meme titles.
- Category names.
- Tag names.
- Collection titles.

The slideshow can be ordered by newest or top rating.

![Meme slideshow](images/slideshow.png)

Live suggestions use HTMX from `https://unpkg.com/htmx.org@2.0.4` and require network access.

## Reports and moderation

A signed-in user other than the owner can report a meme. Report reasons must be at least 10 characters, and the same member cannot report the same meme more than once.

Moderators and staff receive a **Moderation** link in navigation and the footer. They can:

- Filter all/open/reviewed/dismissed reports.
- Open report details.
- Update review status.

The server automatically records the reviewer and review time. Regular members receive 403 for direct moderation requests.

## Roles

The migration creates:

- `Member`: normal content and interaction permissions.
- `Moderator`: member permissions plus report review and catalog moderation permissions.

Superusers retain full access. New public registrations join `Member` automatically.

To make a user a moderator, sign in to `/admin/` as a superuser, open Users, select the user, add the `Moderator` group under Permissions, and save. Signing out and back in picks up the new permission. The Moderation link then appears in the navigation and footer.

## Admin

The Django Admin provides:

- User, group, and permission management.
- Meme processing status/error review.
- Category, tag, collection, comment, vote, and report management.
- Moderator assignment.

## REST API

The browsable API root is `/api/v1/`. Site navigation and the footer both link to it.

Available resources:

```text
/api/v1/memes/
/api/v1/categories/
/api/v1/tags/
/api/v1/collections/
/api/v1/comments/
/api/v1/reports/
```

Public list/detail access is available where appropriate. The router uses DRF viewsets and paginated model serializers. Related owners, authors, reporters, and reviewers are represented with nested read-only public-user objects; clients still submit relationship IDs for writable relationships.

Writes require Django session authentication, CSRF protection, and the relevant ownership or moderator permissions. Validation errors, authentication failures, and permission failures use DRF's standard structured exception responses. A member cannot submit a second report for the same meme.

Moderators can inspect all reports and review one with:

```http
PATCH /api/v1/reports/<id>/
Content-Type: application/json

{"status": "reviewed"}
```

Supported report states are `open`, `reviewed`, and `dismissed`. The server records the reviewer and review timestamp; report text and reporter identity remain read-only during review.

Replacing a meme image through the API starts thumbnail generation only after the database transaction commits. Updating only text does not queue a task, and collection/report writes never start meme processing.

## Initial setup walkthrough

1. Run migrations.
2. Create a superuser.
3. Create or register a regular member.
4. Assign a trusted user to `Moderator` when report review is needed.
5. Create categories and tags.
6. Upload a meme and confirm its thumbnail becomes ready.
7. Create comments and collections.
8. Report the meme from another account and review the report as moderator.

