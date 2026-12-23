"
I am tests that need a resource which does not start.

```smalltalk
(DsSampleWithResource selector: #testPass) run
```
"
Class {
	#name : 'DsSampleWithResource',
	#superclass : 'DsSample',
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'accessing' }
DsSampleWithResource class >> resources [

	^ { DsBrokenResource }
]
