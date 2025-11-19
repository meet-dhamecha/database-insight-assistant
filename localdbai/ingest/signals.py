from django.db.models.signals import pre_delete
from django.dispatch import receiver
from pathlib import Path
import logging

from .models import DataStore
from .services.embedding_manager import embedding_manager

logger = logging.getLogger(__name__)


@receiver(pre_delete, sender=DataStore)
def cleanup_datastore_files(sender, instance, **kwargs):
    """
    Automatically clean up files and embeddings when a DataStore is deleted.
    This runs BEFORE the database record is deleted.
    
    Cleanup includes:
    1. Physical database file from media/databases/
    2. ChromaDB embedding collection from storage/chroma/
    3. Orphaned OperationLog records (optional)
    """
    logger.info(f"Starting cleanup for DataStore {instance.id} ({instance.name})")
    
    # 1. Delete the physical database file
    try:
        if instance.db_file:
            file_path = Path(instance.db_file.path)
            if file_path.exists():
                file_path.unlink()
                logger.info(f"✓ Deleted database file: {file_path}")
            else:
                logger.warning(f"Database file not found: {file_path}")
    except Exception as e:
        logger.error(f"✗ Failed to delete database file: {e}", exc_info=True)
    
    # 2. Delete the ChromaDB embedding collection
    try:
        if instance.embedding_collection:
            embedding_manager.delete_collection(instance.embedding_collection)
            logger.info(f"✓ Deleted embedding collection: {instance.embedding_collection}")
    except Exception as e:
        logger.error(f"✗ Failed to delete embedding collection: {e}", exc_info=True)
    
    # 3. Clean up orphaned OperationLogs
    # Note: OperationLog uses SET_NULL on datastore FK, so they won't auto-delete
    try:
        orphaned_logs = instance.operations.all()
        count = orphaned_logs.count()
        if count > 0:
            orphaned_logs.delete()
            logger.info(f"✓ Deleted {count} orphaned operation log(s)")
    except Exception as e:
        logger.error(f"✗ Failed to delete operation logs: {e}", exc_info=True)
    
    logger.info(f"Cleanup completed for DataStore {instance.id}")
