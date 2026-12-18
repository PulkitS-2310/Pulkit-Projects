from pathlib import Path
import pandas as pd
import sklearn
from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.linear_model import Perceptron, LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix

# Load processed training and validation only.
root = Path(__file__).resolve().parent
train = pd.read_csv(root / 'processed_data/train_70.csv', dtype={'Commandline': str}, keep_default_na=False)
val = pd.read_csv(root / 'processed_data/validation_15.csv', dtype={'Commandline': str}, keep_default_na=False)
assert not set(train.Commandline) & set(val.Commandline)
print('scikit-learn:', sklearn.__version__)
features = {'Bag of Words': CountVectorizer(lowercase=True,max_features=5000), 'Word TF-IDF':TfidfVectorizer(lowercase=True,max_features=5000,ngram_range=(1,2)), 'Character n-grams':TfidfVectorizer(analyzer='char',ngram_range=(3,5),lowercase=True,max_features=5000)}
results=[]
for feature, vectorizer in features.items():
    X_train=vectorizer.fit_transform(train.Commandline)
    X_val=vectorizer.transform(val.Commandline)
    models={'Perceptron':Perceptron(max_iter=1000,random_state=42),'Logistic Regression':LogisticRegression(max_iter=1000,class_weight='balanced',random_state=42),'Linear SVM':LinearSVC(C=1.0,class_weight='balanced',max_iter=5000,random_state=42)}
    for name, model in models.items():
        model.fit(X_train,train.Label)
        pred=model.predict(X_val)
        tn,fp,fn,tp=confusion_matrix(val.Label,pred,labels=[0,1]).ravel()
        row={'Model':name,'Features':feature,'Accuracy':accuracy_score(val.Label,pred),'Precision':precision_score(val.Label,pred,zero_division=0),'Recall':recall_score(val.Label,pred,zero_division=0),'F1-score':f1_score(val.Label,pred,zero_division=0),'TN':tn,'FP':fp,'FN':fn,'TP':tp}
        results.append(row)
        print(name,feature,round(row['F1-score'],4),flush=True)
results=pd.DataFrame(results).sort_values('F1-score',ascending=False)
(root / 'results').mkdir(exist_ok=True)
output=root / 'results/baseline_reproduced.csv'
results.to_csv(output,index=False)
print(results.to_string(index=False))
print('Saved:',output)
