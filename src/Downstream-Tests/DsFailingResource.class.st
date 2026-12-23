"
I am a test resource whose set up fails an assertion.

```smalltalk
DsFailingResource makeAvailable
```
"
Class {
	#name : 'DsFailingResource',
	#superclass : 'TestResource',
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'running' }
DsFailingResource >> setUp [

	super setUp.
	self assert: 3 equals: 4
]
