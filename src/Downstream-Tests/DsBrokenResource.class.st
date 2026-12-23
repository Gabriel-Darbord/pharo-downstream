"
I am a test resource that does not start.

```smalltalk
DsBrokenResource makeAvailable
```
"
Class {
	#name : 'DsBrokenResource',
	#superclass : 'TestResource',
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'running' }
DsBrokenResource >> setUp [

	super setUp.
	self error: 'no resource'
]
