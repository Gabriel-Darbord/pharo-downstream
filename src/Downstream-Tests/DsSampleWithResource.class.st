"
I am tests that need a resource which does not start.

```smalltalk
(DsSampleWithResource selector: #testPass) run
```
"
Class {
	#name : 'DsSampleWithResource',
	#superclass : 'DsSample',
	#classInstVars : [
		'resources'
	],
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'accessing' }
DsSampleWithResource class >> resources [

	^ resources ifNil: [ { DsBrokenResource } ]
]

{ #category : 'accessing' }
DsSampleWithResource class >> resources: classes during: aBlock [
	"Need other resources than the broken one for a while."

	resources := classes.
	^ aBlock ensure: [ resources := nil ]
]
