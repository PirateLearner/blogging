$(document).ready(function(){
    /**
     * Select All checkbox functionality
     */
    $('#checkall_id').on('click',function(){
        if(this.checked){
            $('.checkbox').each(function(){
                this.checked = true;
            });
        }else{
             $('.checkbox').each(function(){
                this.checked = false;
            });
        }
    });
    
    /**
     * Conditionally filter down each checkbox. Update state of global checkbox
     */
    $('.checkbox').on('click',function(){
        if($('.checkbox:checked').length == $('.checkbox').length){
            $('#checkall_id').prop('checked',true);
        }else{
            $('#checkall_id').prop('checked',false);
        }
    });

    var deleteConfirmed = false;
    $('form.card').on('submit', function(e) {
        var action = $('#action').val();
        if (action === 'Delete' && !deleteConfirmed) {
            var checkedCount = $('.checkbox:checked').length;
            if (checkedCount === 0) {
                alert("Please select at least one article to delete.");
                return false;
            }
            e.preventDefault();
            var confirmModal = new bootstrap.Modal(document.getElementById('confirmDeleteModal'));
            confirmModal.show();
            
            $('#btn-modal-confirm-delete').off('click').on('click', function() {
                deleteConfirmed = true;
                confirmModal.hide();
                $('form.card').submit();
            });
            return false;
        }
    });
});