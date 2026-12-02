import Modal from './Modal'
import Button from './Button'

/**
 * Confirmation built on Modal. `loading` disables both buttons and blocks dismissal,
 * so a confirm cannot be submitted twice.
 * For destructive actions, initial focus lands on Cancel.
 */
export default function ConfirmDialog({
    open,
    onClose,
    onConfirm,
    title,
    description,
    children,
    confirmLabel = 'Confirm',
    cancelLabel = 'Cancel',
    variant = 'primary',
    loading = false,
    size = 'md',
}) {
    return (
        <Modal
            open={open}
            onClose={onClose}
            title={title}
            description={description}
            size={size}
            busy={loading}
            footer={
                <>
                    <Button variant="secondary" onClick={onClose} disabled={loading} data-autofocus={variant === 'danger' ? '' : undefined}>
                        {cancelLabel}
                    </Button>
                    <Button variant={variant} onClick={onConfirm} loading={loading}>
                        {confirmLabel}
                    </Button>
                </>
            }
        >
            {children}
        </Modal>
    )
}