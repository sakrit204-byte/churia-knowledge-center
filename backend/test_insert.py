from app.db.supabase_admin import (
    supabase_admin,
)

response = (
    supabase_admin
    .table('content_items')
    .insert({
        'title': 'TEST TITLE',
        'abstract': 'TEST ABSTRACT',
        'content_type': 'article',
        'source_type': 'external',
        'status': 'published',
    })
    .execute()
)

print(response)