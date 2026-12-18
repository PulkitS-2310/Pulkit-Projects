from sklearn.svm import SVC


def svm_with_diff_c(train_label, train_data, test_label, test_data):
    '''
    Use different value of cost c to train a svm model. Then apply the trained model
    on testing label and data.
    
    The value of cost c you need to try is listing as follow:
    c = [0.01, 0.1, 1, 2, 3, 5]
    Please set kernel to 'linear' and keep other parameter options as default.
    No return value is needed
    '''

    ### YOUR CODE HERE
    c = [0.01, 0.1, 1, 2, 3, 5]

    for cost in c:
        model = SVC(C=cost, kernel='linear')
        model.fit(train_data, train_label)
        accuracy = model.score(test_data, test_label)

        total_support_vectors = sum(model.n_support_)

        print("C =", cost)
        print("Accuracy =", accuracy)
        print("Total Support Vectors =", total_support_vectors)
        print()
    ### END YOUR CODE
    

def svm_with_diff_kernel(train_label, train_data, test_label, test_data):
    '''
    Use different kernel to train a svm model. Then apply the trained model
    on testing label and data.
    
    The kernel you need to try is listing as follow:
    'linear': linear kernel
    'poly': polynomial kernel
    'rbf': radial basis function kernel
    Please keep other parameter options as default.
    No return value is needed
    '''

    ### YOUR CODE HERE
    kernels = ['linear', 'poly', 'rbf']

    for k in kernels:
        model = SVC(kernel=k)

        model.fit(train_data, train_label)

        accuracy = model.score(test_data, test_label)

        tsv = sum(model.n_support_)

        print("Kernel =", k)
        print("Accuracy =", accuracy)
        print("Total Support Vectors =", tsv)
        print()



    ### END YOUR CODE
