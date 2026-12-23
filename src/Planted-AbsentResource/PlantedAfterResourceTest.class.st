"
I run after the tests of `PlantedAbsentResourceTest`, and use a method that the planted change removes.

```smalltalk
PlantedAfterResourceTest suite run
```
"
Class {
	#name : 'PlantedAfterResourceTest',
	#superclass : 'TestCase',
	#category : 'Planted-AbsentResource',
	#package : 'Planted-AbsentResource'
}

{ #category : 'tests' }
PlantedAfterResourceTest >> testTotal [

	| account |
	account := PlantedAccount new.
	account deposit: 3.
	self assert: account total equals: 3
]
